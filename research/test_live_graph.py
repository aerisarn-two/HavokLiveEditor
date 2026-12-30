"""Replay mutations against a real paired live_graph.py take."""
import json
import os
from pathlib import Path
import unittest

from live_graph import check_symbols, local_types, verify, verify_pair


class SymbolTest(unittest.TestCase):
    def test_insert_before_state(self):
        state=dict(name="iState_Move",type=3,role=0,flags=0)
        base=dict(events=[],eventFlags=[],properties=[],variables=[state])
        added=dict(state,name="labWeight",type=4)
        with self.assertRaisesRegex(RuntimeError,r"1->2, 1 shifted; \+labWeight@0, iState_Move 0->1"):
            check_symbols(base,dict(base,variables=[added,state]))

    def test_only_declared_local_scalars(self):
        state=dict(name="Speed",type=4,role=0,flags=0)
        base=dict(events=["labEvent"],eventFlags=[0],properties=[],variables=[state],nodes=[])
        for declaration in ("labEvent:real","weaponSpeedMult:real","bIsSynced:bool","labFlag:int"):
            with self.assertRaisesRegex(RuntimeError,"Invalid local variable"):
                local_types(base,[declaration])
        allowed=local_types(base,["labFlag:bool"])
        extra=dict(state,name="labFlag",type=0)
        check_symbols(base,dict(base,variables=[extra,state]),allowed)
        for invalid in ([extra],[extra,extra,state],[dict(extra,type=4),state],
                        [dict(extra,role=1),state],[dict(extra,flags=1),state],
                        [dict(extra,name="labOther"),state],[extra,dict(state,type=3)]):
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

    def test_exercise_reset_is_subject_only(self):
        source={f["seq"]:f for f in self.debug["frames"]}
        for actor in (self.subject,self.peer):
            for pose in self.data["poses"]:
                f=source[pose["seq"]]
                if f["actor"]==actor and f["draw"]>=120:
                    for xyz in pose["supports"]: xyz[0]+=240
            with self.assertRaisesRegex(RuntimeError,"World discontinuity"):
                verify_pair(self.data,resets=[100])
            if actor==self.subject:
                verify_pair(self.data,resets=[120])
            else:
                with self.assertRaisesRegex(RuntimeError,"World discontinuity"):
                    verify_pair(self.data,resets=[120])


class LocalAuditTest(unittest.TestCase):
    def setUp(self):
        source=os.getenv("HLE_LOCAL_TRACE")
        if not source:
            self.skipTest("Set HLE_LOCAL_TRACE to a local insertion followed by a playback probe")
        self.data=json.loads(Path(source).read_bytes())
        self.debug=self.data["debug"]
        self.subject,self.peer=self.debug["actors"]
        self.base,self.inserted,self.probe=self.debug["files"]
        self.old={v["name"]:i for i,v in enumerate(self.base["variables"])}
        self.new={v["name"]:i for i,v in enumerate(self.inserted["variables"])}

    def test_insertion_and_append(self):
        result=verify(self.data)
        n=len(self.old)
        self.assertGreater(len(self.new),n)
        self.assertTrue(any(self.new[k]!=i for k,i in self.old.items()))
        self.assertEqual(self.probe["variables"][:n],self.base["variables"])
        self.assertEqual(result[self.subject]["linkedWords"],[n,len(self.new),n,n+2,n])
        self.assertEqual(result[self.peer]["linkedWords"],[n]*5)
        hits=result[self.subject]["hitSteps"]
        self.assertEqual(hits[:3]+hits[4:],[hits[0]]*4)
        self.assertLess(hits[3],hits[0])
        self.assertEqual(result[self.peer]["hitSteps"],[hits[0]]*5)

    def test_stale_binding(self):
        stale={self.new[k]:i for k,i in self.old.items() if self.new[k]!=i}
        binding=next(b for n in self.inserted["nodes"] for b in n["bindings"] or []
                     if b["kind"]==0 and b["variable"] in stale)
        binding["variable"]=stale[binding["variable"]]
        with self.assertRaisesRegex(RuntimeError,"Changed existing binding"):
            verify(self.data)

    def test_corrupt_manager(self):
        shifted=next(k for k,i in self.old.items() if self.new[k]!=i)
        for kind,names,key,reason in (
            ("variableLink",{shifted},"after","Misdirected variable word"),
            ("actorRead",self.new.keys()-self.old.keys(),"after","Wrong live actor getter"),
            ("vectorRead",self.new,"weight","Wrong vector lookup"),
            ("cacheAfter",self.new,"key","Stale live variable cache"),
            ("channelLink",self.new,"weight","Misdirected channel")):
            row=next(s for s in self.debug["signals"] if s["kind"]==kind and s["name"] in names and s["owner"]==2)
            old=row[key]
            row[key]=self.old[shifted] if kind=="variableLink" else int(not old)
            with self.subTest(kind=kind), self.assertRaisesRegex(RuntimeError,reason):
                verify(self.data)
            row[key]=old

    def test_probe_not_consumed(self):
        frame=next(f for f in self.debug["frames"] if f["owner"]==3 and f["step"]==20)
        rate=next(i for i,v in enumerate(self.probe["variables"]) if v["name"]=="hleProbeRate")
        frame["words"][rate]=0
        with self.assertRaisesRegex(RuntimeError,"Local playback probe inactive"):
            verify(self.data)
