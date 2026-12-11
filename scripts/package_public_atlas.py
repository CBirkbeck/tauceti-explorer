"""Package the two native names-only routes without copying the build checkout."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import re
from zipfile import ZIP_DEFLATED, ZipFile

from page_parts import join, split

ROUTES = ("index.html", "tauceti/index.html")
DATA = re.compile(r'(<script id="atlas-data"[^>]*>)(.*?)(</script>)', re.S)
PART = re.compile(r'<script src="atlas-data/(part-\d\d)\.js\?v=([0-9a-f]{12})" data-atlas-part="\1"></script>')
SHARD = re.compile(r'^\(window\.TauAtlasParts=window\.TauAtlasParts\|\|\[\]\)\.push\((\[.*\])\);\n?$')
FORBIDDEN = {
    "readme", "readmeUrl", "readmeCitations", "summary", "description",
    "statusMarkdown", "progressMarkdown", "markdown", "statement", "evidence",
    "remaining", "frontier", "documents", "sections",
}


def validate(x):
    if isinstance(x, list):
        for v in x:
            validate(v)
    elif isinstance(x, dict):
        forbidden = x.keys() & FORBIDDEN
        if forbidden:
            raise ValueError(f"Unexpected prose fields: {sorted(forbidden)}")
        for v in x.values():
            validate(v)


def package(build: Path, zip_path: Path):
    inventory = {}
    snapshots = set()
    for route in ROUTES:
        path = build / route
        page = path.read_text()
        (match,) = DATA.finditer(page)
        core = json.loads(match[2])
        if core.get("namesOnly") is not True:
            raise ValueError(f"Not a names-only build: {route}")
        tags = PART.findall(page)
        if [name for name, _ in tags] != core["dataParts"]["parts"]:
            raise ValueError(f"Unexpected shard list for {route}")
        parts = {}
        inventory[route] = page.encode()
        for name, digest in tags:
            part_path = path.parent / "atlas-data" / f"{name}.js"
            if part_path.is_symlink():
                raise ValueError(f"Unexpected symlink: {part_path}")
            text = part_path.read_text()
            if sha256(text.encode()).hexdigest()[:12] != digest:
                raise ValueError(f"Unexpected shard digest: {part_path}")
            label, raw = json.loads(SHARD.fullmatch(text)[1])
            if label != name:
                raise ValueError(f"Unexpected shard label: {part_path}")
            parts[name] = json.loads(raw)
            inventory[part_path.relative_to(build).as_posix()] = text.encode()
        assembled = join(core, parts)
        if split(assembled) != (core, parts):
            raise ValueError(f"Duplicate or incomplete shard data for {route}")
        validate(assembled)
        if not all(re.fullmatch(r"Layer \d+", s["title"]) and
                   re.fullmatch(r".+#layer-[0-9a-f]{20}", s["id"]) for s in assembled["stages"]):
            raise ValueError(f"Source-derived layer title or ID: {route}")
        snapshots.add(assembled["taucetiProgress"]["exportedAt"])
    if len(snapshots) != 1:
        raise ValueError("Routes were built from different progress snapshots")
    with ZipFile(zip_path, "x", compression=ZIP_DEFLATED) as zip_file:
        for name, data in sorted(inventory.items()):
            zip_file.writestr(name, data)
    with ZipFile(zip_path) as zip_file:
        if zip_file.namelist() != sorted(inventory) or any(
            zip_file.read(name) != data for name, data in inventory.items()
        ):
            raise ValueError("Archive differs from validated native routes")
    return sorted(inventory)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("zip", type=Path)
    args = parser.parse_args()
    print(*package(args.build, args.zip), sep="\n")
