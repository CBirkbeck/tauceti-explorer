"""Roadmap text cannot cross the native sharding boundary."""
from copy import deepcopy
from pathlib import Path
import json
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from public_metadata import project
from page_parts import join, split


class TestPublicMetadata(unittest.TestCase):
    def test_route_and_prose_boundary(self):
        rid = "tauceti:TauCetiRoadmap/AccessibleCopresheaves"
        sid = rid + "#hidden-source-slug"
        leak = "PRIVATE-SENTINEL-ROADMAP-PROSE"
        data = dict(
            meta={}, roadmaps=[dict(id=rid, title="Accessible copresheaves", origin="tauceti",
                stages=[sid], readme=leak, preview={"text": leak})],
            stages=[dict(id=sid, owner=rid, title=leak, description=leak)],
            groups=[], edges=[], stageEdges=[],
            progress={"stages": {sid: {"status": "complete", "snapshotStatus": {"nested": leak}}}},
            taucetiProgress={"roadmaps": {rid: {"assessment": leak, "activity": {"weekly": [{"nested": leak}]}}}},
            roadmapDistances={"roadmaps": {}}, roadmapClassification={"roadmaps": {}}, live={},
            documents=[{"text": leak}],
        )
        original = deepcopy(data)
        body = project(data, {rid: "Completed/AccessibleCopresheaves/README.md"})
        self.assertEqual(data, original)
        core, shards = split(body)
        self.assertEqual(join(core, shards), body)
        serialized = json.dumps([core, shards])
        self.assertNotIn(leak, serialized)
        self.assertNotIn("hidden-source-slug", serialized)
        stage = body["stages"][0]
        self.assertEqual(stage["title"], "Layer 1")
        self.assertEqual(body["progress"]["stages"][stage["id"]]["status"], "complete")
        self.assertTrue(body["roadmaps"][0]["sourcePath"].endswith("/Completed/AccessibleCopresheaves/README.md"))
