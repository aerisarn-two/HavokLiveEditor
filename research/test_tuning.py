import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from tuning import contacts, enqueue, snapshot, targets


class Tuning(unittest.TestCase):
    receipt = dict(preview=True, sourceSha256="a"*64, inputs=[
        dict(name="hleTuneBrake", low=.1, high=.35, initial=.25),
        dict(name="hleTuneEase", low=.2, high=.6, initial=.45)])

    def test_orders_and_exclusive_serial(self):
        names = ["hleTuneEase=.3", "hleTuneBrake=.21"]
        command = targets(self.receipt, [.25, .45], names)
        self.assertEqual(command, "tune 0.21 0.3")
        for edits in [names*2, ["Speed=2"], ["hleTuneEase=nan"], ["hleTuneBrake=.36"]]:
            with self.assertRaises(ValueError):
                targets(self.receipt, [.25, .45], edits)
        with tempfile.TemporaryDirectory() as d:
            enqueue(Path(d), "lab", 1, command)
            with self.assertRaises(FileExistsError):
                enqueue(Path(d), "lab", 1, "reset")
            self.assertEqual((Path(d)/"lab-1.txt").read_text().strip(), command)

    def test_readback(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"chosen.json"
            row = [.21, .25, .600000024, .449999988]
            for rows in [[row], [row, [.22, *row[1:]]], [[.21, .24, .45, .45]]*2]:
                with self.assertRaises(ValueError):
                    snapshot(self.receipt, rows, path)
                self.assertFalse(path.exists())
            snapshot(self.receipt, [row]*2, path)
            self.assertEqual([k["value"] for k in json.loads(path.read_text())["inputs"]], row[::2])

    def test_rotating_frame_and_unloaded_step(self):
        basis = np.array([np.eye(3), [[0,-1,0],[1,0,0],[0,0,1]], np.eye(3)])
        roots = np.array([[0,0,0],[1,0,0],[20,0,0]])
        tips = np.array([[[1,0,0]], [[1,1,0]], [[21,0,0]]])
        heights = np.array([[0.],[0.],[2.]])
        result = contacts(np.arange(90,93), tips, heights, roots, basis)
        self.assertEqual((result["slip"], result["localStep"], result["rootStep"]), (1,0,19))
        self.assertEqual((result["worst"], result["unsupported"]), ([90,0],1))
        with self.assertRaises(ValueError):
            contacts(np.array([90,92,93]), tips, heights, roots, basis)
        heights[0] = np.nan
        with self.assertRaises(ValueError):
            contacts(np.arange(3), tips, heights, roots, basis)


if __name__ == "__main__":
    unittest.main()
