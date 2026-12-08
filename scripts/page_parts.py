"""The atlas's data in parts beside its page, so that no file of the published site nears GitHub's limit.

The page carried all its data in one inline block. Once Tau Ceti's roadmaps passed a thousand (2026-12-08), the block
passed 80 MB, even without the READMEs (scripts/tauceti_progress.py, leave_readmes), and it grows with every roadmap
the Progress page adds; GitHub refuses a push with a file over 100 MB, and the pages are committed four times a day.
Most of the data is the roadmaps, their layers and the links between roadmaps and between layers: those now go into
PARTS scripts beside the page (atlas-data/part-NN.js), each roadmap's in the part its id's hash names, so that a part holds
about one roadmap in PARTS, keeps its name from one build to the next and changes only when one of its roadmaps does.
The page loads them as it loads its own scripts, before it reads its data, and puts every record back at its place
(src/app.js); an offline copy carries them inline. What the page reads is the same as before.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

FOLDER = "atlas-data"
PARTS = 16
# The tables that go into the parts, each with the roadmap a record belongs to.
SPLIT = ("roadmaps", "stages", "stageEdges", "edges")
# GitHub refuses a push with a file over 100 MB (104,857,600 bytes); a build that writes a file this large fails first.
LIMIT = 95_000_000


def part_of(roadmap_id: str) -> str:
    return "part-%02d" % (int.from_bytes(hashlib.sha1(roadmap_id.encode("utf-8")).digest()[:4], "big") % PARTS)


def split(atlas: dict) -> tuple[dict, dict]:
    """The core the page carries inline, and the parts by name: each part is {table: [[index, record], ...]}. The core
    keeps how long each table is and which parts there are (dataParts). The atlas itself is left as it was."""
    owners = {stage["id"]: stage.get("owner") for stage in atlas.get("stages", [])}
    owner = {"roadmaps": lambda record: record.get("id"), "stages": lambda record: record.get("owner"),
             "stageEdges": lambda record: owners.get(record.get("source")) or record.get("source"),
             "edges": lambda record: record.get("source")}
    core, parts, counts = dict(atlas), {}, {}
    for key in SPLIT:
        records = atlas.get(key)
        if not isinstance(records, list):
            continue
        counts[key] = len(records)
        del core[key]
        for index, record in enumerate(records):
            parts.setdefault(part_of(str(owner[key](record))), {}).setdefault(key, []).append([index, record])
    core["dataParts"] = {"folder": FOLDER, "counts": counts, "parts": sorted(parts)}
    return core, parts


def join(core: dict, parts: dict) -> dict:
    """The atlas `split` took apart, as the page puts it back (src/app.js)."""
    atlas = dict(core)
    spec = atlas.pop("dataParts")
    for key, count in spec["counts"].items():
        atlas[key] = [None] * count
    for name in spec["parts"]:
        for key, rows in parts[name].items():
            for index, record in rows:
                atlas[key][index] = record
    return atlas


def script(name: str, part: dict) -> str:
    """A part as a script: its JSON handed to the page as a string, which a browser reads faster than a literal."""
    text = json.dumps(json.dumps(part, ensure_ascii=False, separators=(",", ":")), ensure_ascii=False)
    text = text.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    return f"(window.TauAtlasParts=window.TauAtlasParts||[]).push([{json.dumps(name)},{text}]);\n"


def write(folder: Path, parts: dict) -> dict:
    """Write each part into `folder`, removing any part a build wrote there before that this one does not; the
    script tags that load them, and each part's size. A part that grew past LIMIT raises: GitHub would refuse it."""
    folder.mkdir(parents=True, exist_ok=True)
    sizes, tags = {}, []
    for name in sorted(parts):
        data = script(name, parts[name]).encode("utf-8")
        if len(data) > LIMIT:
            raise ValueError(f"{folder.name}/{name}.js would be {len(data):,} bytes, over the {LIMIT:,} a published file may have: "
                             "raise PARTS in scripts/page_parts.py")
        path = folder / f"{name}.js"
        if not path.exists() or path.read_bytes() != data:
            path.write_bytes(data)
        sizes[name] = len(data)
        # The hash in the address makes a browser read a part again when it changes, and keep it while it does not.
        tags.append(f'<script src="{FOLDER}/{name}.js?v={hashlib.sha256(data).hexdigest()[:12]}" data-atlas-part="{name}"></script>')
    for path in folder.glob("part-*.js"):
        if path.stem not in parts:
            path.unlink()
    return {"tags": "".join(tags), "sizes": sizes}
