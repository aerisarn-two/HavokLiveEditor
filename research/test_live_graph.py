"""Replay mutations against a real paired live_graph.py take."""
import json
import os
from pathlib import Path
import unittest

from live_graph import verify


class LiveSwapTest(unittest.TestCase):
    def setUp(self):
        source=os.getenv("HLE_LIVE_TRACE")
        if not source:
            self.skipTest("Set HLE_LIVE_TRACE to a paired trace.json with HitFrame feedback and world markers")
        self.data=json.loads(Path(source).read_bytes())
        self.debug=self.data["debug"]
        self.subject,self.peer=self.debug["actors"]

    def test_receipts(self):
        result=verify(self.data)
        self.assertEqual(len(result[self.peer]["generations"]),1)
        self.assertTrue(result[self.subject]["hitSteps"])
        self.assertTrue(result[self.subject]["worldExcursion"])

    def test_old_feedback(self):
        self.debug["revisions"][0]["measurement"]["graph"]=0
        with self.assertRaisesRegex(RuntimeError,"Stale measurement"):
            verify(self.data)

    def test_peer_replaced(self):
        next(f for f in self.debug["frames"] if f["actor"]==self.peer)["graph"]=99
        with self.assertRaisesRegex(RuntimeError,"generation count"):
            verify(self.data)

    def test_false_restore(self):
        next(s for s in self.debug["signals"] if s["kind"]=="revision" and s["key"]==500)["after"]=0
        with self.assertRaisesRegex(RuntimeError,"swap receipts"):
            verify(self.data)

    def test_duplicate_hit(self):
        self.data["tags"].append(next(t for t in self.data["tags"] if t["tag"]=="HitFrame"))
        with self.assertRaisesRegex(RuntimeError,"duplicate HitFrame"):
            verify(self.data)

    def test_wrong_contract(self):
        self.debug["files"][1]["variables"][0]["flags"]^=1
        with self.assertRaisesRegex(RuntimeError,"Incompatible graph symbols"):
            verify(self.data)

    def test_missing_marker(self):
        self.data["poses"][50]["direct"]=0
        with self.assertRaisesRegex(RuntimeError,"Missing world marker"):
            verify(self.data)

    def test_world_snap(self):
        for xyz in self.data["poses"][200]["supports"]:
            xyz[0]+=980
        with self.assertRaisesRegex(RuntimeError,"World discontinuity"):
            verify(self.data)
