"""Replay mutations against a real paired live_graph.py take."""
import json
import os
from pathlib import Path
import unittest

from live_graph import check_symbols, local_types, verify


class SymbolTest(unittest.TestCase):
    def test_insert_before_state(self):
        state=dict(name="iState_FellrunnerSwim",type=3,role=0,flags=0)
        base=dict(events=[],eventFlags=[],properties=[],variables=[state])
        added=dict(state,name="frRearSupport",type=4)
        with self.assertRaisesRegex(RuntimeError,r"1->2, 1 shifted; \+frRearSupport@0, iState_FellrunnerSwim 0->1"):
            check_symbols(base,dict(base,variables=[added,state]))

    def test_only_declared_local_scalars(self):
        state=dict(name="Speed",type=4,role=0,flags=0)
        base=dict(events=["frRoar"],eventFlags=[0],properties=[],variables=[state],nodes=[])
        for declaration in ("frRoar:real","weaponSpeedMult:real","bIsSynced:bool","frRearLow0:int"):
            with self.assertRaisesRegex(RuntimeError,"Invalid local variable"):
                local_types(base,[declaration])
        allowed=local_types(base,["frRearLow0:bool"])
        extra=dict(state,name="frRearLow0",type=0)
        check_symbols(base,dict(base,variables=[extra,state]),allowed)
        for invalid in ([extra],[extra,extra,state],[dict(extra,type=4),state],
                        [dict(extra,role=1),state],[dict(extra,flags=1),state],
                        [dict(extra,name="frRearLow1"),state],[extra,dict(state,type=3)]):
            with self.assertRaisesRegex(RuntimeError,"local schema"):
                check_symbols(base,dict(base,variables=invalid),allowed)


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


class LocalAuditTest(unittest.TestCase):
    def setUp(self):
        source=os.getenv("HLE_LOCAL_TRACE")
        if not source:
            self.skipTest("Set HLE_LOCAL_TRACE to the foot82 -> foot83 -> probe trace")
        self.data=json.loads(Path(source).read_bytes())
        self.debug=self.data["debug"]
        self.subject,self.peer=self.debug["actors"]

    def test_insertion_and_append(self):
        result=verify(self.data)
        self.assertEqual(result[self.subject]["linkedWords"],[109,112,109,111,109])
        self.assertEqual(result[self.subject]["hitSteps"],[29,29,29,24,29])
        self.assertEqual(result[self.peer]["linkedWords"],[109]*5)
        self.assertEqual(result[self.peer]["hitSteps"],[29]*5)

    def test_stale_binding(self):
        node=next(n for n in self.debug["files"][1]["nodes"] if n["name"]=="SwimForward")
        node["bindings"][0]["variable"]-=3
        with self.assertRaisesRegex(RuntimeError,"Changed existing binding"):
            verify(self.data)

    def test_corrupt_manager(self):
        for kind,name,key,value,reason in (
            ("variableLink","iState_FellrunnerSwim","after",89,"Misdirected variable word"),
            ("actorRead","frRearLow1","after",1,"Wrong live actor getter"),
            ("vectorRead","frFallenDirection","weight",0,"Wrong vector lookup"),
            ("cacheAfter","Speed","key",89,"Stale live variable cache"),
            ("channelLink","TimeDelta","weight",0,"Misdirected channel")):
            row=next(s for s in self.debug["signals"] if s["kind"]==kind and s["name"]==name and s["owner"]==2)
            old=row[key]
            row[key]=value
            with self.subTest(kind=kind), self.assertRaisesRegex(RuntimeError,reason):
                verify(self.data)
            row[key]=old

    def test_probe_not_consumed(self):
        frame=next(f for f in self.debug["frames"] if f["owner"]==3 and f["step"]==20)
        frame["words"][-1]=0
        with self.assertRaisesRegex(RuntimeError,"Local playback probe inactive"):
            verify(self.data)
