"""Merged cache integrity and stale mapping checks against real stock data."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from preview import OUT, SET_REQUEST
from set_inspector import SetSource, ranges, target
from speed_write import helper, rollback


class SetWrite(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(dir=OUT)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = self.root/"Data"

    def open(self, label, mode=None):
        if mode:
            path = self.data/"Meshes/AnimationSetDataSingleFile.txt"
            path.parent.mkdir(parents=True)
            path.write_bytes(helper("--set-fixture",mode))
        self.w = SetSource(self.data,self.root/label)
        self.sets = self.w.inventory("HorseProject")

    def request(self, disk=0, hands=0, old=0):
        s = self.sets[disk]
        return SET_REQUEST.pack(2,0,0xff000800,hands,disk,s["runtime"],1,old,1-old,0,
                                b"HorseProject",s["name"].encode(),b"attackStart_Attack2",ranges(s).encode())

    def restore(self, label):
        rollback(self.data,self.root/label/"1.json",resolve=target,archive=self.w.archive)

    def test_archive_reverse_and_recover(self):
        self.open("first")
        request = self.request()
        self.w.save(request)
        self.assertEqual(self.w.path.read_bytes(),helper("--set-fixture","moving"))
        with self.assertRaises(RuntimeError):
            self.w.save(request)
        self.open("reverse")
        self.w.save(self.request(old=1))
        self.assertEqual(self.w.path.read_bytes(),helper("--set-bytes"))
        with self.assertRaises(RuntimeError):
            self.restore("first")
        self.restore("reverse")
        self.restore("first")
        self.assertFalse(target(self.data).exists())

    def test_separate_preload_wrong_hands_and_external_edit(self):
        self.open("paired","paired")
        original = self.w.path.read_bytes()
        for request in (self.request(1,1), self.request(1).replace(b"0..0",b"0..1"),
                        self.request(1).replace(b"Attack2",b"Attack1"),self.request(2)):
            with self.assertRaises(RuntimeError):
                self.w.save(request)
        self.assertEqual(original,self.w.path.read_bytes())
        self.w.path.write_bytes(original+b"external")
        with self.assertRaisesRegex(RuntimeError,"changed externally"):
            self.w.save(self.request(1))
        self.assertEqual(self.w.path.read_bytes(),original+b"external")
        self.w.path.write_bytes(original)
        self.w.save(self.request(1))
        changed = self.w.path.read_bytes()
        self.assertEqual(len(original),len(changed))
        self.assertEqual([(x,y) for x,y in zip(original,changed) if x!=y],[(48,49)])
        self.restore("paired")
        self.assertEqual(self.w.path.read_bytes(),original)

    def test_unowned_split_is_not_editable(self):
        self.open("split","split")
        with self.assertRaises(RuntimeError):
            self.w.save(self.request())
        self.assertEqual(self.w.path.read_bytes(),self.w.source.read_bytes())

    def test_sphere_same_event_different_owners(self):
        source = SetSource(self.data,self.root/"sphere")
        sets = source.inventory("SphereCenturion")
        event = "attackStartBackSlash"
        def request(disk):
            s = sets[disk]
            i, = [i for i,a in enumerate(s["attacks"]) if a["EventName"]==event]
            return SET_REQUEST.pack(2,0,0xff000800,0,disk,s["runtime"],i,0,1,0,b"SphereCenturion",
                                    s["name"].encode(),event.encode(),ranges(s).encode())
        with self.assertRaises(RuntimeError):
            source.save(request(0))
        source.save(request(1))
        expected, = [a for a in sets[1]["attacks"] if a["EventName"]==event]
        expected["MovingAttack"] = 1
        self.assertEqual(sets,SetSource(self.data,self.root/"readback").inventory("SphereCenturion"))


if __name__=="__main__":
    unittest.main()
