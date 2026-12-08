import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import page_parts  # noqa: E402


def atlas(roadmaps=40):
    ids = [f"tauceti:TauCetiRoadmap/R{n}" for n in range(roadmaps)]
    stages = [{"id": f"{rid}#layer-{k}", "owner": rid, "description": f"Layer {k} of {rid}. " * 20} for rid in ids for k in range(3)]
    return {"roadmaps": [{"id": rid, "title": rid} for rid in ids], "stages": stages,
            "stageEdges": [{"source": f"{rid}#layer-0", "target": f"{rid}#layer-1"} for rid in ids],
            "edges": [{"source": a, "target": b, "evidence": [{"line": 3}]} for a, b in zip(ids, ids[1:])],
            "progress": {"stages": {stages[0]["id"]: {"status": "complete"}}}}


class Parts(unittest.TestCase):
    """The atlas's layers and links in parts beside the page (scripts/page_parts.py, src/app.js)."""

    def test_the_parts_put_back_are_the_atlas(self):
        data = atlas()
        core, parts = page_parts.split(data)
        self.assertEqual(page_parts.join(core, parts), data)
        # The core carries no roadmap, layer or link, only how many there are and which parts hold them.
        self.assertFalse({"roadmaps", "stages", "stageEdges", "edges"} & set(core))
        self.assertEqual(core["dataParts"]["counts"], {"roadmaps": 40, "stages": 120, "stageEdges": 40, "edges": 39})
        self.assertEqual(core["dataParts"]["parts"], sorted(parts))
        self.assertLessEqual(len(parts), page_parts.PARTS)

    def test_a_roadmap_keeps_its_part_and_a_change_touches_only_that_part(self):
        before = page_parts.split(atlas())[1]
        changed = atlas()
        changed["stages"][0]["description"] = "Rewritten."
        after = page_parts.split(changed)[1]
        moved = sorted(name for name in after if after[name] != before[name])
        self.assertEqual(moved, [page_parts.part_of("tauceti:TauCetiRoadmap/R0")])
        # A roadmap, its layers, the links between them and its links to other roadmaps are in its part.
        part = after[moved[0]]
        self.assertTrue(all(record["owner"] == "tauceti:TauCetiRoadmap/R0" or page_parts.part_of(record["owner"]) == moved[0]
                            for _, record in part["stages"]))
        self.assertIn([0, changed["stageEdges"][0]], part["stageEdges"])
        self.assertIn([0, changed["edges"][0]], part["edges"])
        self.assertIn([0, changed["roadmaps"][0]], part["roadmaps"])

    def test_the_parts_are_scripts_the_page_loads_and_stale_ones_go(self):
        folder = Path(tempfile.mkdtemp(prefix="atlas-parts-"))
        self.addCleanup(shutil.rmtree, folder, True)
        (folder / "part-99.js").write_text("old", encoding="utf-8")
        core, parts = page_parts.split(atlas())
        written = page_parts.write(folder, parts)
        self.assertEqual(sorted(path.stem for path in folder.glob("*.js")), sorted(parts))
        tags = re.findall(r'<script src="atlas-data/(part-\d\d)\.js\?v=[0-9a-f]{12}" data-atlas-part="\1"></script>', written["tags"])
        self.assertEqual(tags, sorted(parts))
        # Each is one call that hands the page its part's JSON as a string.
        for name in parts:
            text = (folder / f"{name}.js").read_text(encoding="utf-8")
            found = re.fullmatch(r'\(window\.TauAtlasParts=window\.TauAtlasParts\|\|\[\]\)\.push\(\[("part-\d\d"),(.*)\]\);\n', text, re.S)
            self.assertEqual(json.loads(found.group(1)), name)
            self.assertEqual(json.loads(json.loads(found.group(2))), parts[name])
        self.assertEqual(written["sizes"], {name: (folder / f"{name}.js").stat().st_size for name in parts})

    def test_a_part_that_github_would_refuse_fails_the_build(self):
        folder = Path(tempfile.mkdtemp(prefix="atlas-parts-"))
        self.addCleanup(shutil.rmtree, folder, True)
        with mock.patch.object(page_parts, "LIMIT", 1000), self.assertRaisesRegex(ValueError, "PARTS"):
            page_parts.write(folder, page_parts.split(atlas())[1])


if __name__ == "__main__":
    unittest.main()
