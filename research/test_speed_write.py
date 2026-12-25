"""Integration checks with the installed archive as input and a disposable output."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from preview import SAVE_REQUEST
from speed_write import Writer, helper, rollback


def horse(old=275.5, new=270):
    return SAVE_REQUEST.pack(2, 0, b"HorseProject", 60, 0, 12, 0, old, 268.22278, new)


def wolf(revision=1):
    return SAVE_REQUEST.pack(2, revision, b"WolfProject", 100, 1, 1, .05, 48.5, 12.332576, 48)


class WriteBack(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = self.root / "Data"
        self.writer = Writer(self.data, self.root / "history")

    def test_patch_and_restore(self):
        w = self.writer
        w.save(horse())
        first = w.path.read_bytes()
        original = w.source.read_bytes()
        self.assertEqual(len(first), len(original))
        self.assertEqual([i for i, (a, b) in enumerate(zip(first, original)) if a != b], [135920, 135921])
        w.save(wolf())
        second = w.path.read_bytes()
        self.assertNotEqual(second, first)
        self.assertEqual(second[135919:135923], first[135919:135923])
        with self.assertRaises(RuntimeError):
            rollback(self.data, w.history / "1.json")
        rollback(self.data, w.history / "2.json")
        self.assertEqual(w.path.read_bytes(), first)
        rollback(self.data, w.history / "1.json")
        self.assertFalse(w.path.exists())

    def test_existing_loose_and_conflict(self):
        path = self.data / "Meshes/SpeedDataSingleFile.txt"
        path.parent.mkdir(parents=True)
        original = helper("--speed-bytes").replace(b"\r\n", b"\n", 1)
        path.write_bytes(original)
        w = Writer(self.data, self.root / "loose")
        self.assertEqual(w.path, path)
        w.save(horse())
        self.assertEqual(len(path.read_bytes()), len(original))
        with patch("speed_write.os.replace", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                w.save(wolf())
        self.assertEqual(w.revision, 1)
        self.assertFalse(list(path.parent.glob(".hle-speed-*")))
        rollback(self.data, w.history / "1.json")
        with self.assertRaisesRegex(RuntimeError, "changed externally"):
            w.save(wolf())
        self.assertEqual(path.read_bytes(), original)

    def test_invalid_point_and_stale_request(self):
        for request in [horse(old=276), horse(new=320), wolf()]:
            with self.assertRaises(RuntimeError):
                self.writer.save(request)
        self.assertFalse(self.writer.path.exists())


if __name__ == "__main__":
    unittest.main()
