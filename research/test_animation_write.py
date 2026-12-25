"""Use real archive bytes, with sandbox-only destinations."""
import math
import json
import os
import struct
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from animation_write import AnimationWriter, FIELDS, target
from event_write import restore
from preview import ANIM_REQUEST
from speed_write import rollback


class AnimationWrite(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = self.root / "Data"
        self.open("initial")

    def open(self, label):
        self.w = AnimationWriter(self.data, self.root / label, "HorseProject")

    def save(self, field, old, new, index=0, clip="Attack2"):
        ordinal = next(i for i, c in enumerate(self.w.clips) if c["Name"] == clip)
        self.w.save(ANIM_REQUEST.pack(2, 0, ordinal, FIELDS.index(field), index, old, new))

    def test_event_only_and_rollback(self):
        before = self.w.source.read_bytes().splitlines(keepends=True)
        self.save("EventCache", .566667, .9, 3)
        after = self.w.path.read_bytes().splitlines(keepends=True)
        self.assertEqual(len(before), len(after))
        self.assertEqual([(a,b) for a,b in zip(before, after) if a != b],
                         [(b"HitFrame:0.566667\r\n", b"HitFrame:0.9\r\n")])
        rollback(self.data, self.w.history / "1.json", resolve=target, archive=self.w.archive)
        self.assertFalse(self.w.path.exists())

    def test_synchronized_annotation_and_relative_trigger(self):
        self.save("Event", .566667, .9, 3)
        first = self.w.history / "event.json"
        cache = self.w.path.read_bytes()
        self.open("trigger")
        self.save("Event", 1.32533, 1.16, 4)
        second = self.w.history / "event.json"
        for journal, pos, value in [(first,2240,.9),(second,57888,1.16-4/3)]:
            asset, _ = json.loads(journal.read_text())["files"]
            original = journal.with_name("event-0.before").read_bytes()
            after = Path(asset["path"]).read_bytes()
            self.assertEqual(original[:pos]+original[pos+4:], after[:pos]+after[pos+4:])
            self.assertAlmostEqual(struct.unpack_from("<f",after,pos)[0],value,places=5)
        with self.assertRaises(RuntimeError):
            restore(self.data,first)
        restore(self.data,second)
        self.assertEqual(cache,self.w.path.read_bytes())
        restore(self.data,first)
        self.assertFalse(any(p.is_file() for p in self.data.rglob("*")))

    def test_source_only_detects_drift_and_preserves_loose_override(self):
        self.save("EventSource", .566667, .75, 3)
        self.assertFalse(self.w.path.exists())
        path = self.data/"meshes/actors/horse/animations/attack2.hkx"
        before = path.read_bytes()
        self.open("resync")
        clip = next(c for c in self.w.clips if c["Name"] == "Attack2")
        self.assertEqual(self.w.events.label(clip,3)[0],2)
        self.save("Event", .566667, .9, 3)
        restore(self.data,self.w.history/"event.json")
        self.assertEqual(before,path.read_bytes())
        self.assertFalse(self.w.path.exists())

    def test_interrupted_pair_and_stale_hkx(self):
        link = os.link
        def fail_cache(src,dst):
            if dst == self.w.path:
                raise OSError("cache write failed")
            return link(src,dst)
        with patch("event_write.os.link",side_effect=fail_cache), self.assertRaises(OSError):
            self.save("Event", .566667, .9, 3)
        self.assertFalse(any(p.is_file() for p in self.data.rglob("*")))
        path = self.data/"meshes/actors/horse/animations/attack2.hkx"
        path.write_bytes(b"external")
        with self.assertRaisesRegex(RuntimeError,"changed externally"):
            self.save("Event", .566667, .9, 3)
        self.assertEqual(path.read_bytes(),b"external")
        self.assertFalse(self.w.path.exists())

    def test_apply_existing_cache_time_to_drifted_source(self):
        self.save("EventCache", .566667, .9, 3)
        cache = self.w.path.read_bytes()
        self.open("repair")
        self.save("Event", .9, .9, 3)
        self.assertEqual(self.w.path.read_bytes(),cache)
        self.open("check")
        clip = next(c for c in self.w.clips if c["Name"] == "Attack2")
        self.assertEqual(self.w.events.label(clip,3)[0],1)

    def test_repeated_annotation_and_ambiguous_time(self):
        with self.assertRaisesRegex(RuntimeError, "Ambiguous cache occurrence"):
            self.save("Event", 1.03333, 1.01, 3, "StaggerBackLarge")
        self.save("Event", .7, .8, 2, "TurnLoopingRight")
        self.open("check")
        events = self.w.events.records["TurnLoopingRight"][0]["occurrences"]
        feet = [e["time"] for e in events if e["name"] == "FootBack"]
        self.assertEqual(len(feet),2)
        self.assertAlmostEqual(feet[0],.23333333)
        self.assertAlmostEqual(feet[1],.8)

    def test_shared_annotation_synchronizes_only_its_six_owners(self):
        original = self.w.clips
        walk = next(c for c in original if c["Name"] == "WalkForward")
        self.assertIn("Shared by 6 clips", self.w.events.label(walk,0)[1])
        self.save("Event", .2, .15, 0, "WalkForward")
        self.open("check")
        users = [c["Name"] for c in original if c["CacheIndex"] == 88]
        self.assertEqual(len(users),6)
        self.assertEqual([c["Name"] for c,o in zip(self.w.clips, original) if c != o], users)
        for c, old in zip(self.w.clips, original):
            if c["Name"] in users:
                self.assertEqual(c["Events"][0], dict(Name="FootFront", Time=.15))
                self.assertEqual(c["Events"][1:],old["Events"][1:])
                self.assertEqual(self.w.events.label(c,0)[0],1)

    def test_shared_duration_and_clip_local_playback(self):
        original = self.w.clips
        self.save("Duration", 4, 5, clip="Idle")
        self.open("duration")
        self.assertEqual(self.w.clips, original)
        self.assertEqual(self.w.moves[4]["XYZ"][-1][0], 5)
        self.assertEqual(self.w.moves[4]["Quat"][-1][0], 5)
        self.save("Playback", 1, .8, clip="Idle")
        self.open("playback")
        self.assertEqual(self.w.moves[4]["Duration"], 5)
        self.assertEqual([c["Name"] for c,o in zip(self.w.clips,original) if c != o], ["Idle"])

    def test_keys_and_stale_source(self):
        self.save("Y", 130.78, 126, 6)
        self.open("xyz")
        self.assertEqual(self.w.moves[1]["XYZ"][6][2], 126)
        self.save("Yaw", 0, 30)
        self.open("rotation")
        self.assertAlmostEqual(self.w.moves[1]["Quat"][0][3], math.sin(math.pi/12), places=5)
        self.w.path.write_bytes(b"external edit")
        with self.assertRaisesRegex(RuntimeError, "changed externally"):
            self.save("Travel", 1, .8)
        self.assertEqual(self.w.path.read_bytes(), b"external edit")

    def test_bad_event_times_and_stale_values(self):
        for old,new in ((.566667,.2), (.566667,1.9), (.55,.7), (.566667,.566667)):
            with self.assertRaises(RuntimeError):
                self.save("Event", old, new, 3)
        self.assertFalse(self.w.path.exists())


if __name__ == "__main__":
    unittest.main()
