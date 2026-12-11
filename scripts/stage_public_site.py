"""Stage only checked Atlas assets and the separate paper catalogues for Pages."""
import argparse
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from package_public_atlas import package

ROOT = Path(__file__).resolve().parents[1]


def stage(build: Path, site: Path, checkout: Path = ROOT):
    # Never publish the checkout or even the entire build directory.
    if site.resolve().is_relative_to(checkout.resolve()) or site.resolve().is_relative_to(build.resolve()):
        raise ValueError("Publish to a new directory outside the checkout and build tree")
    site.mkdir()
    with TemporaryDirectory() as temp:
        archive = Path(temp) / "atlas.zip"
        files = package(build, archive)
        with ZipFile(archive) as z:
            for name in files:
                target = site / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(z.read(name))

    listing = build / "definitions.html"
    if not listing.is_file() or listing.is_symlink() or "Key definitions · Tau Ceti Atlas" not in listing.read_text():
        raise ValueError("Missing the generated key-definitions catalogue")
    (site / listing.name).write_bytes(listing.read_bytes())
    files.append(listing.name)

    # items.html is a distinct catalogue of published papers. Its only
    # runtime assets are its index and numbered paper records, never roadmaps.
    items = checkout / "items.html"
    if not items.is_file() or items.is_symlink() or "data/items/index.json" not in items.read_text():
        raise ValueError("Missing the paper-item catalogue")
    (site / items.name).write_bytes(items.read_bytes())
    files.append(items.name)
    index_name = "data/items/index.json"
    index = json.loads((checkout / index_name).read_text())
    if not index.get("papers") or len(index["papers"]) != index["counts"]["papers"]:
        raise ValueError("Invalid item catalogue index")
    (site / index_name).parent.mkdir(parents=True)
    (site / index_name).write_bytes((checkout / index_name).read_bytes())
    files.append(index_name)
    for number, paper in enumerate(index["papers"]):
        name = f"data/items/{number}.json"
        record = json.loads((checkout / name).read_text())
        if record["paper"] != paper["id"] or set(record) != {"paper", "summary", "status", "items"}:
            raise ValueError(f"Wrong paper record: {name}")
        if any(not isinstance(entry, dict) or set(entry) - {
            "id", "kind", "name", "statement", "locator", "status", "planned",
            "library", "note", "prerequisites", "api", "uses",
        } for entry in record["items"]):
            raise ValueError(f"Unexpected item fields: {name}")
        for entry in record["items"]:
            # Layer headings are not publication information. Remove former
            # roadmaps' human-readable layer slugs from catalogue pointers.
            if "planned" in entry:
                entry["planned"] = list(dict.fromkeys(
                    re.sub(r"#.*$", "", item) for item in entry["planned"]
                    if isinstance(item, str)
                ))
        (site / name).write_text(json.dumps(record, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        files.append(name)

    if sorted(files) != sorted(p.relative_to(site).as_posix() for p in site.rglob("*") if p.is_file()):
        raise ValueError("Unexpected files in Pages package")
    return sorted(files)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("site", type=Path)
    args = parser.parse_args()
    public = stage(args.build, args.site)
    print(f"Validated {len(public)} public files; no source checkout or roadmap snapshots")
