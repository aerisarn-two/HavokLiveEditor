"""Use real SE files; all authoring paths are disposable."""
import struct
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest

from animation_write import AnimationWriter
from hkx_reload import Reload, decode, poses, snapshot
from preview import RELOAD, RELOAD_COMMAND
from reload_trial import fixture
from speed_write import digest


class ReloadTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def editor(self, project="HorseProject", clip="Attack2", history="log"):
        writer = AnimationWriter(self.root/"Data",self.root/history,project)
        return Reload(writer,clip,self.root/"work.hkx")

    def test_incompatible_revisions(self):
        e = self.editor()
        other = self.editor("DeerProject","CLIP_Idle_Default","deer")
        for raw in (e.raw[:-1],e.stock+b"x",other.raw,None):
            with self.assertRaises(RuntimeError):
                e.validate(raw)
        for what,at,n in (("ordered",e.info["events"][2]["offset"],.95),
                          ("finite",e.info["duration"],float("nan")),
                          ("rotation",e.info["offset"]+28,3)):
            with self.subTest(what=what):
                raw = bytearray(e.raw)
                struct.pack_into("<f",raw,at,n)
                with self.assertRaises(RuntimeError):
                    e.validate(raw)

    def test_stale_save_and_rollback(self):
        e = self.editor()
        fixture(e,"event")
        session = bytearray(RELOAD_COMMAND+176)
        change = e.publish(session,snapshot(e.watch))
        with self.assertRaises(RuntimeError):
            e.save(2)
        edited = e.watch.read_bytes()
        e.watch.write_bytes(e.raw)
        with self.assertRaises(RuntimeError):
            e.save(1)
        self.assertFalse(e.path.exists())
        e.watch.write_bytes(edited)
        e.save(1)
        self.assertEqual(digest(e.path.read_bytes()),change["sha256"])
        loose = self.editor(history="loose")
        self.assertEqual(loose.stock,edited)
        modified = bytearray(loose.raw)
        poses(loose.info,modified)[:,1,2] += 3
        loose.watch.write_bytes(modified)
        loose.publish(bytearray(RELOAD_COMMAND+176),modified)
        loose.save(1)
        self.assertEqual(loose.path.read_bytes(),modified)
        with self.assertRaises(RuntimeError):
            e.rollback()
        loose.rollback()
        self.assertEqual(e.path.read_bytes(),edited)
        e.rollback()
        self.assertFalse(e.path.exists())

    def test_motion_export(self):
        e = self.editor("HorseProject","Idle")
        fixture(e,"motion")
        blob = e.watch.read_bytes()
        info,raw = decode(blob)
        self.assertTrue((poses(info,raw)==poses(e.info,e.raw)).all())
        payload,meta = e.validate(blob)
        self.assertEqual(struct.unpack_from("<I",meta,4)[0],2)
        self.assertEqual(struct.unpack_from("<4f",payload,len(payload)-16),(0,32,0,0))
        broken = bytearray(blob)
        struct.pack_into("<f",broken,info["motion"]["duration"],1)
        with self.assertRaises(RuntimeError):
            e.validate(broken)

    def test_grouped_stock_annotations(self):
        e = self.editor("WolfProject","Main_Idle_Wolf")
        raw = bytearray(e.raw)
        poses(e.info,raw)[:,e.marker,2] += 1
        _,meta = e.validate(raw)
        self.assertEqual(struct.unpack_from("<I",meta,8)[0],0)
        struct.pack_into("<f",raw,e.info["events"][1]["offset"],1.25)
        with self.assertRaises(RuntimeError):
            e.validate(raw)

    def test_watcher_reject_restore_and_disk_commands(self):
        e = self.editor("DeerProject","CLIP_Idle_Default")
        session = bytearray(RELOAD_COMMAND+176)
        session[16] = 1
        fixture(e,"pose")
        edited = e.watch.read_bytes()
        def wait(at,expected):
            deadline = time.monotonic()+8
            while time.monotonic()<deadline:
                if struct.unpack_from("<I",session,at)[0]==expected:
                    return
                time.sleep(.005)
            self.fail(f"Timeout waiting for {expected} at {at}: {e.changes}")
        def accept(serial,kind):
            wait(RELOAD,serial)
            self.assertEqual(struct.unpack_from("<I",session,RELOAD+8)[0],kind)
            struct.pack_into("<I",session,RELOAD+4,serial)
        with e.serve(session):
            accept(1,1)
            struct.pack_into("<II",session,RELOAD_COMMAND,2,1)
            wait(RELOAD_COMMAND,3)
            self.assertEqual(e.path.read_bytes(),edited)
            e.watch.write_bytes(edited[:1024])
            accept(2,2)
            e.watch.write_bytes(edited)
            accept(3,1)
            e.watch.write_bytes(e.stock)
            accept(4,0)
            self.assertEqual(e.path.read_bytes(),edited)
            struct.pack_into("<I",session,RELOAD_COMMAND,5)
            wait(RELOAD_COMMAND,6)
            self.assertFalse(e.path.exists())


if __name__=="__main__":
    unittest.main()
