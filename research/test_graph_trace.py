"""Negative controls against the live QASmoke traces, without starting Skyrim."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from graph_trace import (Graph, HORSE, OUT, PRIVATE, analyze, check_capture, fixture, helper, isolated_assets,
                         graph_actor, overrides, project_index, report, sources)


class ProjectIndexTest(unittest.TestCase):
    def test_explicit_actor_uses_race_graph(self):
        wolf = graph_actor("023ABE:Skyrim.esm",[],"WolfProject")
        self.assertEqual(wolf["projectPath"],"meshes/actors/canine/wolfproject.hkx")
        with self.assertRaisesRegex(RuntimeError,"NPC race uses"):
            graph_actor(wolf["form"],[],"DogProject")

    def test_loose_mod_without_stock_identity_or_animation_cache(self):
        # A new project in the same folder can retain the original rig and
        # animations but point at a completely different behavior directory.
        with TemporaryDirectory(dir=OUT) as folder:
            data = Path(folder)
            root = data/"Meshes/Actors/Horse"
            (root/"Characters").mkdir(parents=True)
            (root/"ModGraphs").mkdir()
            files = isolated_assets()
            (root/"New Mount.hkx").write_bytes(files["meshes/actors/horse/hle01project.hkx"])
            character = files["meshes/actors/horse/characters/hle01.hkx"]
            self.assertEqual(character.count(b"Behaviors\\HLE01Behavior.hkx"),1)
            (root/"Characters/hle01.hkx").write_bytes(character.replace(b"Behaviors\\",b"ModGraphs\\"))
            graph = root/"ModGraphs/HLE01Behavior.hkx"
            project = "Meshes/Actors/Horse/New Mount.hkx"
            with self.assertRaisesRegex(RuntimeError,"Missing HKX"):
                project_index(project,overrides(data))
            graph.write_bytes(files[PRIVATE])
            index = project_index(project,overrides(data))
            self.assertEqual(index["entry"],"meshes/actors/horse/modgraphs/hle01behavior.hkx")
            self.assertEqual(index["origins"][index["entry"]],str(graph))
            self.assertEqual(index["origins"][index["rig"]],"Skyrim - Animations.bsa")
            self.assertEqual([g["path"] for g in index["graphs"]],[index["entry"]])
            self.assertTrue(any("/sharedkillmoves/" in s["path"] and s["available"] for s in index["slots"]))
            idle, = [n for n in index["graphs"][0]["nodes"] if n["name"]=="Idle" and
                     n["type"]=="hkbClipGenerator"]
            self.assertEqual(idle["details"]["binding"],dict(path="meshes/actors/horse/animations/idle.hkx",
                                                              slots=[4],origin="Skyrim - Animations.bsa"))

    def test_loose_clip_outside_character_slots(self):
        # A file exists under the new path, but the character still lists Idle.hkx.
        with TemporaryDirectory(dir=OUT) as folder:
            data = Path(folder)
            graph = data/HORSE
            graph.parent.mkdir(parents=True)
            raw = helper("--actor-hkx",HORSE)
            old = b"Animations\\Idle.hkx"
            self.assertEqual(raw.count(old+b"\0"),7)  # Multiple generators share the same animation.
            graph.write_bytes(raw.replace(old+b"\0",b"Animations\\Mod1.hkx\0"))
            clip = data/"meshes/actors/horse/animations/mod1.hkx"
            clip.parent.mkdir()
            clip.write_bytes(helper("--actor-hkx","meshes/actors/horse/animations/idle.hkx"))
            result = project_index("meshes/actors/horse/horseproject.hkx",overrides(data))
            idle, = [n for n in result["graphs"][0]["nodes"] if n["name"]=="Idle" and
                     n["type"]=="hkbClipGenerator"]
            self.assertEqual(idle["details"]["binding"]["origin"],str(clip))
            self.assertEqual(idle["details"]["binding"]["slots"],[])

    def test_canine_ownership_by_stored_paths(self):
        dog,wolf = [project_index(f"meshes/actors/canine/{p}project.hkx",{}) for p in ("dog","wolf")]
        self.assertIn("/behaviors wolf/",wolf["entry"])
        self.assertIn("/behaviors/",dog["entry"])
        self.assertTrue(dog["hashes"].keys().isdisjoint(wolf["hashes"]))
        for manifest in (dog,wolf):
            self.assertEqual(len(manifest["graphs"]),4)
            self.assertEqual({e["target"] for e in manifest["references"]},
                             {g["path"] for g in manifest["graphs"][1:]})

    def test_duplicate_character_slots_do_not_pick_first(self):
        key = "meshes/actors/horse/characters/horse.hkx"
        character = helper("--actor-hkx",key)
        with TemporaryDirectory(dir=OUT) as folder:
            path = Path(folder)/"horse.hkx"
            path.write_bytes(character.replace(b"Animations\\Attack1.hkx\0",b"Animations\\Attack2.hkx\0"))
            result = project_index("meshes/actors/horse/horseproject.hkx",{key:str(path)})
            clips = {n["name"]:n["details"]["binding"] for n in result["graphs"][0]["nodes"]
                     if n["type"]=="hkbClipGenerator"}
            self.assertEqual(clips["Attack2"]["slots"],[0,1])
            self.assertEqual(clips["Attack1"]["slots"],[])

    def test_loose_animation_changed_before_staging(self):
        with TemporaryDirectory(dir=OUT) as folder:
            data = Path(folder)/"Data"
            key = "meshes/actors/horse/animations/idle.hkx"
            clip = data/key
            clip.parent.mkdir(parents=True)
            clip.write_bytes(helper("--actor-hkx",key))
            events = SimpleNamespace(loose=overrides(data),index=dict(root="meshes/actors/horse",hashes={}))
            graph = Graph(SimpleNamespace(events=events,project={"Stem":"HorseProject"},loose=False),None)
            clip.write_bytes(b"partial write")
            with patch("graph_trace.GAME",Path(folder)/"sandbox"), self.assertRaisesRegex(
                    RuntimeError,"Project changed during staging"):
                graph.stage(bytearray())

    def test_reference_cycle(self):
        key = "meshes/actors/bear/behaviors/bearbehavior.hkx"
        data = helper("--actor-hkx",key)
        name = b"Behaviors\\QuadrupedBehavior.hkx"
        self.assertEqual(data.count(name+b"\0"),1)
        with TemporaryDirectory(dir=OUT) as folder:
            file = Path(folder)/"cycle.hkx"
            file.write_bytes(data.replace(name,b"Behaviors\\BearBehavior.hkx".ljust(len(name),b"\0")))
            with self.assertRaisesRegex(RuntimeError,"reference cycle"):
                project_index("meshes/actors/bear/bearproject.hkx",{key:str(file)})


class GraphFixtureTest(unittest.TestCase):
    def test_interned_names_keep_local_ids_and_types(self):
        from graph_sync import conflicts
        files = {
            "wolf":dict(events=[dict(name="IdleStop",id=28),dict(name="idleStop",id=54)],
                        variables=[dict(name="IsBashing",id=0,type=0)],properties=[]),
            "other":dict(events=[dict(name="IdleStop",id=0)],
                         variables=[dict(name="isBashing",id=4,type=3)],properties=[]),
        }
        collisions,variants = conflicts(files)
        self.assertEqual(collisions,[dict(path="wolf",kind="events",name="idlestop",ids=[28,54])])
        self.assertEqual(variants,{"isbashing":{0:["wolf"],3:["other"]}})

    def test_isolated_symbols_and_edge(self):
        assets = isolated_assets()
        with TemporaryDirectory(dir=OUT) as folder:
            path = Path(folder)/"hle01behavior.hkx"
            path.write_bytes(assets[PRIVATE])
            graphs = json.loads(helper("--graph-index","meshes/actors/horse",
                                       request=json.dumps({PRIVATE:str(path)}).encode()))
        files = {g["path"]:g for g in graphs}
        stock,edit = files[HORSE],files[PRIVATE]
        self.assertEqual(edit["events"],stock["events"])
        self.assertEqual(edit["variables"],stock["variables"])
        self.assertEqual(edit["eventFlags"],stock["eventFlags"])
        self.assertEqual(edit["properties"],stock["properties"])
        sync = [n["details"]["syncVariable"] for n in stock["nodes"]
                if (n["details"] or {}).get("startMode")==1]
        self.assertEqual([stock["variables"][i]["name"] for i in sync],["iSyncSprintState"]*4)
        self.assertEqual(edit["events"][132],"IdleChairSitting")
        def edges(g):
            root, = [n for n in g["nodes"] if n["name"]=="RootBehavior"]
            return root["details"]["edges"]
        self.assertFalse(any(e["id"]==132 for e in edges(stock)))
        added, = [e for e in edges(edit) if e["id"]==132]
        attack, = [e for e in edges(edit) if e["id"]==129]
        self.assertEqual(added,attack | {"id":132})

    def test_only_one_new_edge_and_symbol(self):
        def index(overrides):
            g, = json.loads(helper("--graph-index","meshes/actors/horse",request=json.dumps(overrides).encode()))
            # Serialization shifts __data__ offsets. Compare topology and condition sharing.
            nodes = {n["offset"]:i for i,n in enumerate(g["nodes"])}
            nodes[-1] = -1
            conditions = {-1:-1}
            del g["data"],g["hash"]
            g["root"] = nodes[g["root"]]
            for node in g["nodes"]:
                del node["offset"]
                details = node["details"] or {}
                for key in ("child","modifier"):
                    if key in details:
                        details[key] = nodes[details[key]]
                for state in details.get("states",[]):
                    state["generator"] = nodes[state["generator"]]
                for edge in details.get("edges",[]):
                    edge["effect"] = nodes[edge["effect"]]
                    edge["condition"] = conditions.setdefault(edge["condition"],len(conditions))
            return g

        with TemporaryDirectory(dir=OUT) as folder:
            path = Path(folder)/"horsebehavior.hkx"
            path.write_bytes(fixture())
            edited = index({HORSE:str(path)})
        self.assertEqual(edited["events"].pop(),"HLE_Attack2")
        self.assertEqual(edited["eventFlags"].pop(),0)
        root, = [n for n in edited["nodes"] if n["name"]=="RootBehavior"]
        edges = root["details"]["edges"]
        added, = [e for e in edges if e["id"]==141]
        original, = [e for e in edges if e["id"]==129]
        self.assertEqual(added,original | {"id":141})
        edges.remove(added)
        self.assertEqual(edited,index({}))


class GraphReplayTest(unittest.TestCase):
    def setUp(self):
        path = OUT/"graph-bear.json"
        if not path.exists():
            self.skipTest("Run actors.py --graph-smoke bear first")
        self.data = json.loads(path.read_bytes())
        self.trace = self.data["debug"]
        self.actor = self.trace["actors"][0]
        self.frames = [f for f in self.trace["frames"] if f["actor"]==self.actor]
        self.signals = [s for s in self.trace["signals"] if s["actor"]==self.actor]

    def replay(self):
        check_capture(self.trace)
        analyze(self.data,self.actor,self.frames,self.signals,"bear")

    def test_wrong_template(self):
        index = sources(self.trace)
        clip = next(n for f in self.frames for n in f["nodes"]
                    if n["source"] and index[n["source"]][1]["name"]=="Attack2")
        clip["delta"] += 16
        with self.assertRaisesRegex(RuntimeError,"offset mismatch"):
            self.replay()

    def test_wrong_local_id(self):
        event = next(s for s in self.signals if s["name"]=="attackStart_Attack2" and s["after"]==22)
        event["key"] = 49  # Valid in the parent only.
        with self.assertRaisesRegex(RuntimeError,"Wrong local event"):
            self.replay()

    def test_wrong_predicate(self):
        s = next(s for s in self.signals if s["kind"]=="condition" and "iCharacterSelector" in s["name"])
        s["key"] ^= 1
        with self.assertRaisesRegex(RuntimeError,"Predicate disagrees"):
            self.replay()

    def test_wrong_weight(self):
        for s in self.signals:
            if s["kind"]=="blend":
                s["weight"] = s["phase"]
        with self.assertRaisesRegex(RuntimeError,"Engine weight diverges"):
            self.replay()

    def test_referenced_clip_wrong_character_slot(self):
        manifest = project_index("meshes/actors/bear/bearproject.hkx",{})
        graphs = {g["path"]:g for g in manifest["graphs"]}
        for g in self.trace["files"]:
            self.assertEqual(g["hash"],graphs[g["path"]]["hash"])
            g.update(graphs[g["path"]])
        check_capture(self.trace)
        index = sources(self.trace)
        clip = next(n for f in self.frames for n in f["nodes"] if n["kind"]==2 and n["source"]
                    and index[n["source"]][0]["path"]!=manifest["entry"])
        clip["value"] += 1
        with self.assertRaisesRegex(RuntimeError,"Clip binding mismatch"):
            check_capture(self.trace)


class GraphLifetimeTest(unittest.TestCase):
    def setUp(self):
        path = OUT/"graph-lifetime.json"
        if not path.exists():
            self.skipTest("Run actors.py --graph-smoke lifetime first")
        self.data = json.loads(path.read_bytes())
        self.debug = self.data["debug"]
        self.actor = self.debug["actors"][0]

    def test_graph_address_reused_without_generation_change(self):
        end = next(s for s in self.debug["signals"] if s["kind"]=="retirement" and s["actor"]==self.actor)
        frame = next(f for f in self.debug["frames"] if f["actor"]==self.actor and f["order"]>end["order"])
        frame["graph"] = end["key"]
        with self.assertRaisesRegex(RuntimeError,"Retired graph token reused"):
            report(self.data,"lifetime")

    def test_detach_is_not_destruction(self):
        rows = self.debug["lifetime"]
        rows[:] = [r for r in rows if r["id"]!=58394]
        with self.assertRaisesRegex(RuntimeError,"Missing retirement of graph"):
            report(self.data,"lifetime")

    def test_lost_receipt_on_new_graph(self):
        seq = {f["seq"] for f in self.debug["frames"] if f["actor"]==self.actor and f["draw"]>300}
        tags = self.data["tags"]
        tags[:] = [e for e in tags if e["seq"] not in seq or e["tag"]!="HitFrame"]
        with self.assertRaisesRegex(RuntimeError,"Expected one HitFrame"):
            report(self.data,"lifetime")

    def test_peer_also_rebuilt(self):
        peer = self.debug["actors"][1]
        calls = [r for r in self.debug["lifetime"] if r["id"]==38048 and r["actor"]==peer]
        calls[-1]["manager"] += 1
        with self.assertRaisesRegex(RuntimeError,"Peer identity changed"):
            report(self.data,"lifetime")


class GraphReplacementTest(unittest.TestCase):
    def setUp(self):
        path = OUT/"graph-replace.json"
        if not path.exists():
            self.skipTest("Run actors.py --graph-smoke replace first")
        self.data = json.loads(path.read_bytes())
        self.rows = self.data["debug"]["lifetime"]

    def test_changed_clone_source(self):
        clone, = [r for r in self.rows if r["id"]==58340]
        clone["data"] += 1
        with self.assertRaisesRegex(RuntimeError,"Unexpected graph clone source"):
            report(self.data,"replace")

    def test_different_variable_map(self):
        setter, = [r for r in self.rows if r["id"]==58352 and r["bindingMap"]]
        setter["bindingMap"] += 1
        with self.assertRaisesRegex(RuntimeError,"Changed shared variableMap"):
            report(self.data,"replace")


class IsolatedStageTest(unittest.TestCase):
    def setUp(self):
        path = OUT/"graph-stage.json"
        if not path.exists():
            self.skipTest("Run actors.py --graph-smoke stage first")
        self.data = json.loads(path.read_bytes())
        self.rows = self.data["debug"]["lifetime"]

    def test_reused_stock_map(self):
        clone, = [r for r in self.rows if r["id"]==58340]
        clone["eventMap"] = self.rows[0]["eventMap"]
        with self.assertRaisesRegex(RuntimeError,"Invalid staged eventMap"):
            report(self.data,"stage")

    def test_release_of_unrelated_graph(self):
        release, = [r for r in self.rows if r["id"]==58394 and r["flags"]&1]
        release["obj"] = self.rows[0]["graph"]
        with self.assertRaisesRegex(RuntimeError,"Leaked staged"):
            report(self.data,"stage")

    def test_leaked_source(self):
        self.rows[:] = [r for r in self.rows if r["id"]!=58394 or r["flags"]]
        with self.assertRaisesRegex(RuntimeError,"No delayed source cleanup"):
            report(self.data,"stage")

    def test_premature_attachment(self):
        self.rows.append(dict(id=32900,draw=201))
        with self.assertRaisesRegex(RuntimeError,"Published rejected"):
            report(self.data,"stage")


class CharacterRebindTest(unittest.TestCase):
    def setUp(self):
        path = OUT/"graph-rebind.json"
        if not path.exists():
            self.skipTest("Run actors.py --graph-smoke rebind first")
        self.data = json.loads(path.read_bytes())
        self.debug = self.data["debug"]

    def test_inactive_slot_also_changed(self):
        slots = self.debug["privateManifest"]["slots"]
        slots[2]["path"],slots[3]["path"] = slots[3]["path"],slots[2]["path"]
        with self.assertRaisesRegex(RuntimeError,"Unexpected character slot order"):
            report(self.data,"rebind")

    def test_missing_attack1_link(self):
        node = next(n for n in self.debug["files"][1]["nodes"] if n["name"]=="Attack1")
        node["details"]["binding"]["slots"] = []
        with self.assertRaisesRegex(RuntimeError,"Wrong character link"):
            report(self.data,"rebind")

    def test_stale_animation_control_between_events(self):
        private = {f["seq"] for f in self.debug["frames"] if f["owner"]==2}
        sample = next(f for f in self.data["animation"]["frames"] if f["seq"] in private and .45<f["local"]<.5)
        sample["binding"] = 1
        with self.assertRaisesRegex(RuntimeError,"Wrong live Attack2 control"):
            report(self.data,"rebind")

    def test_control_inherits_private_slot(self):
        sources_by_id = sources(self.debug)
        n = next(n for f in self.debug["frames"] if f["actor"]==self.debug["actors"][1] and f["draw"]>380
                 for n in f["nodes"] if n["source"] and sources_by_id[n["source"]][1]["name"]=="Attack2")
        n["value"] = 0
        with self.assertRaisesRegex(RuntimeError,"Clip binding mismatch"):
            report(self.data,"rebind")

    def test_wrong_private_character(self):
        private = self.debug["privateManifest"]
        private["hashes"][private["character"]] = self.debug["manifest"]["hashes"][self.debug["manifest"]["character"]]
        with self.assertRaisesRegex(RuntimeError,"Wrong character fixture"):
            report(self.data,"rebind")

    def test_unchanged_or_leaked_slot(self):
        index = sources(self.debug)
        for owner,draw in ((2,340),(1,570)):
            node = next(n for f in self.debug["frames"] if f["actor"]==self.debug["actors"][0]
                        and f["draw"]>draw and f["owner"]==owner for n in f["nodes"]
                        if n["source"] and index[n["source"]][1]["name"]=="Attack2")
            node["value"] ^= 1
            with self.assertRaisesRegex(RuntimeError,"Clip binding mismatch"):
                report(self.data,"rebind")
            node["value"] ^= 1


class GraphBoundaryTest(unittest.TestCase):
    def capture(self,mode):
        path = OUT/f"graph-{mode}.json"
        if not path.exists():
            self.skipTest(f"Run actors.py --graph-smoke {mode} first")
        return json.loads(path.read_bytes())

    def test_branch_wrong_modifier_event(self):
        data = self.capture("branch-private")
        probe, = [n for n in data["debug"]["files"][1]["nodes"] if n["name"]=="HLE_HitProbe"]
        probe["details"]["input"] = 24
        with self.assertRaisesRegex(RuntimeError,"Wrong nested event probe"):
            report(data,"branch-private")

    def test_reference_child_needs_its_own_event_map(self):
        data = self.capture("reference-private")
        rows = data["debug"]["lifetime"]
        sources = [r["source"] for r in rows if r["id"]=="asset" and 270<r["draw"]<=500]
        first,second = [r for r in rows if r["id"]==58350 and r["obj"] in sources and
                        270<r["draw"]<=500 and r["bindingMap"]]
        second["bindingMap"] = first["bindingMap"]
        with self.assertRaisesRegex(RuntimeError,"Missing child eventMap"):
            report(data,"reference-private")

    def test_reference_untranslated_event(self):
        data = self.capture("reference-private")
        root,child = data["debug"]["files"][1:]
        child["events"] = root["events"]
        with self.assertRaisesRegex(RuntimeError,"Missing child event remap"):
            report(data,"reference-private")

    def test_reference_child_leak_on_restore(self):
        data = self.capture("reference-private")
        rows = data["debug"]["lifetime"]
        child = [r["source"] for r in rows if r["id"]=="asset" and 270<r["draw"]<=500][1]
        rows.remove(next(r for r in rows if r["draw"]>500 and r["id"]==58352 and r["obj"]==child))
        with self.assertRaisesRegex(RuntimeError,"Referenced graph retained maps"):
            report(data,"reference-private")

    def test_branch_requires_single_receipt(self):
        data = self.capture("branch-private")
        tag, = [t for t in data["tags"] if t["tag"]=="cannedTurnStrafeLeft90"]
        data["tags"].append(tag.copy())
        with self.assertRaisesRegex(RuntimeError,"Expected one probe receipt"):
            report(data,"branch-private")

    def test_branch_rejects_stock_node_count_on_attach(self):
        data = self.capture("branch-private")
        attacks = [r for r in data["debug"]["lifetime"] if r["id"]==38048]
        attacks[2]["staticNodes"] = 177
        with self.assertRaisesRegex(RuntimeError,"Wrong live project"):
            report(data,"branch-private")

    def test_branch_does_not_disappear_at_state_change(self):
        data = self.capture("branch-private")
        debug = data["debug"]
        probe, = [i for i,(_,n) in sources(debug).items() if n["name"]=="HLE_HitProbe"]
        last = max((f for f in debug["frames"] if any(n["source"]==probe for n in f["nodes"])),
                   key=lambda f:f["order"])
        last["nodes"] = [n for n in last["nodes"] if n["source"]!=probe]
        with self.assertRaisesRegex(RuntimeError,"Probe leaked or detached"):
            report(data,"branch-private")

    def test_camera_call_without_change(self):
        data = self.capture("camera")
        for row in data["debug"]["lifetime"]:
            if row["id"]==38048:
                row["view"] = 9
        with self.assertRaisesRegex(RuntimeError,"Missing private Attack2 camera switch"):
            report(data,"camera")

    def test_failed_load(self):
        data = self.capture("world")
        next(s for s in data["debug"]["signals"] if s["name"]=="SKSE" and s["key"]==3)["after"] = 0
        with self.assertRaisesRegex(RuntimeError,"failed load"):
            report(data,"world")

    def test_cross_save_requires_earlier_target(self):
        data = self.capture("cross-save")
        rows = data["debug"]["lifetime"]
        first,second = [r for r in rows if r["id"]==35727]
        self.assertNotEqual(first["save"],second["save"])
        next(r for r in rows if r["id"]==35728)["save"] = second["save"]
        with self.assertRaisesRegex(RuntimeError,"earlier stock save"):
            report(data,"cross-save")

    def test_failed_restore(self):
        data = self.capture("world")
        next(s for s in data["debug"]["signals"] if s["name"]=="Restore stock graph")["after"] = 0
        with self.assertRaisesRegex(RuntimeError,"Missing explicit stock recovery"):
            report(data,"world")

    def test_stale_cache_after_load(self):
        data = self.capture("world")
        attacks = [r for r in data["debug"]["lifetime"] if r["id"]==38048]
        attacks[-2]["cache"] = attacks[-4]["cache"]
        with self.assertRaisesRegex(RuntimeError,"Wrong post-load graph identities"):
            report(data,"world")

    def test_private_binding_after_recovery(self):
        data = self.capture("world")
        next(s for s in data["debug"]["signals"] if s["kind"]=="world" and s["key"]==290)["after"] = 0
        with self.assertRaisesRegex(RuntimeError,"Wrong reloaded Attack2 binding"):
            report(data,"world")

    def test_idle_while_mounted_is_not_quiet(self):
        data = self.capture("mount")
        next(s for s in data["debug"]["signals"] if s["kind"]=="mount" and s["key"]==620)["weight"] = 0
        with self.assertRaisesRegex(RuntimeError,"Unsafe replacement preflight"):
            report(data,"mount")

    def test_graph_flag_does_not_prove_engine_read(self):
        data = self.capture("mount")
        next(r for r in data["debug"]["lifetime"] if r["id"]=="syncActorResult")["ok"] = 0
        with self.assertRaisesRegex(RuntimeError,"Missing engine bIsSynced read"):
            report(data,"mount")

    def test_rider_uses_different_scene(self):
        data = self.capture("mount")
        next(s for s in data["debug"]["signals"] if s["kind"]=="paired" and s["before"]==869)["clone"] = 0
        with self.assertRaisesRegex(RuntimeError,"Mismatched synchronized scene"):
            report(data,"mount")

    def test_sync_slot_is_not_the_child_slot(self):
        data = self.capture("mount")
        s = next(s for s in data["debug"]["signals"] if s["kind"]=="paired" and s["before"]==1657)
        s["after"] = s["before"]
        with self.assertRaisesRegex(RuntimeError,"Wrong rider binding or phase"):
            report(data,"mount")

    def test_pair_end_precedes_horse_deactivation(self):
        data = self.capture("mount")
        rows = data["debug"]["lifetime"]
        next(r for r in rows if r["id"]==63049 and r["slot"]==52)["draw"] = next(
            r["draw"] for r in rows if r["id"]==63049 and r["slot"]==1656)
        with self.assertRaisesRegex(RuntimeError,"Unmatched synchronized lifetime"):
            report(data,"mount")

    def test_wrong_support_role(self):
        data = self.capture("mount")
        node = next(n for n in data["debug"]["files"][1]["nodes"] if n["name"]=="pa_HorseExit")
        node["details"]["lead"] = False
        with self.assertRaisesRegex(RuntimeError,"Wrong paired role"):
            report(data,"mount")


class GraphSwapTest(unittest.TestCase):
    def setUp(self):
        path = OUT/"graph-swap.json"
        if not path.exists():
            self.skipTest("Run actors.py --graph-smoke swap first")
        self.data = json.loads(path.read_bytes())
        self.debug = self.data["debug"]
        self.rows = self.debug["lifetime"]
        self.calls = [r for r in self.rows if r["id"]==38048]

    def test_used_peer_model(self):
        bind = next(r for r in self.rows if r["id"]==63596)
        bind["model"] = self.calls[1]["model"]
        with self.assertRaisesRegex(RuntimeError,"model binding"):
            report(self.data,"swap")

    def test_reused_manager(self):
        self.calls[2]["manager"] = self.calls[0]["manager"]
        with self.assertRaisesRegex(RuntimeError,"Expected new manager"):
            report(self.data,"swap")

    def test_restore_kept_private_maps(self):
        self.calls[4]["variableMap"] = self.calls[2]["variableMap"]
        with self.assertRaisesRegex(RuntimeError,"Wrong live project"):
            report(self.data,"swap")

    def test_lost_old_manager(self):
        self.rows[:] = [r for r in self.rows if r["id"]!=63411]
        with self.assertRaisesRegex(RuntimeError,"Missing outgoing manager"):
            report(self.data,"swap")

    def test_leaked_private_source(self):
        self.rows[:] = [r for r in self.rows if not (r["id"]==58394 and not r["flags"] and r["draw"]>500)]
        with self.assertRaisesRegex(RuntimeError,"Private source not released"):
            report(self.data,"swap")

    def test_wrong_input(self):
        self.calls[2]["input"] = "attackStart_Attack2"
        with self.assertRaisesRegex(RuntimeError,"Wrong replay input"):
            report(self.data,"swap")

    def test_notification_before_last_idle_update(self):
        self.calls[2]["draw"] -= 2
        with self.assertRaisesRegex(RuntimeError,"Dispatch does not match"):
            report(self.data,"swap")

    def test_peer_retired(self):
        end = next(s for s in self.debug["signals"] if s["kind"]=="retirement")
        end["actor"] = self.debug["actors"][1]
        with self.assertRaisesRegex(RuntimeError,"Unexpected retirement"):
            report(self.data,"swap")


class GraphSyncTest(unittest.TestCase):
    def setUp(self):
        path = OUT/"graph-sync.json"
        if not path.exists():
            self.skipTest("Run actors.py --graph-smoke sync first")
        self.data = json.loads(path.read_bytes())
        self.debug = self.data["debug"]

    def private(self,kind,name):
        return next(r for r in self.debug["signals"] if r["kind"]==kind and r["owner"]==2
                    and r["name"].casefold()==name.casefold())

    def test_bad_type_accepted(self):
        self.private("migration","Rejected type: blendFast")["weight"] = .2
        with self.assertRaisesRegex(RuntimeError,"type rejection"):
            report(self.data,"sync")

    def test_bad_cache_address(self):
        self.private("cacheLink","bIsSynced")["key"] = -2
        with self.assertRaisesRegex(RuntimeError,"misdirected cache"):
            report(self.data,"sync")

    def test_lazy_lookup(self):
        self.private("cacheAfter","bInJumpState")["key"] = -1
        with self.assertRaisesRegex(RuntimeError,"misdirected cache"):
            report(self.data,"sync")

    def test_wrong_channel(self):
        self.private("channelLink","Speed")["key"] = 207557
        with self.assertRaisesRegex(RuntimeError,"actor channel"):
            report(self.data,"sync")

    def test_stale_getter(self):
        self.private("actorRead","iSyncSprintState")["after"] ^= 1
        with self.assertRaisesRegex(RuntimeError,"getter disagrees"):
            report(self.data,"sync")

    def test_wrong_vector_component(self):
        self.private("vectorRead","TargetLocation")["after"] ^= 1
        with self.assertRaisesRegex(RuntimeError,"vector getter"):
            report(self.data,"sync")

    def test_missing_silent_bit(self):
        self.private("eventLink","SyncLeft")["before"] = 2
        with self.assertRaisesRegex(RuntimeError,"flags or reverse"):
            report(self.data,"sync")

    def test_wrong_dispatch(self):
        next(r for r in self.debug["lifetime"] if r["id"]=="inputID" and r["local"]==132)["local"] = 129
        with self.assertRaisesRegex(RuntimeError,"Wrapper resolved"):
            report(self.data,"sync")

    def test_different_input_is_not_a_blend_control(self):
        with self.assertRaisesRegex(RuntimeError,"Wrong replay input"):
            report(self.data,"blend")

    def test_early_selector_despite_long_blend(self):
        attack = next(r for r in self.debug["signals"] if r["kind"]=="event" and
                      r["key"]==132 and r["after"]==21 and r["before"]==0)
        frame = sorted((f for f in self.debug["frames"] if f["owner"]==2 and f["order"]>attack["order"]),
                       key=lambda f:f["order"])[1]
        names = [v["name"] for v in self.debug["files"][1]["variables"]]
        frame["words"][names.index("iSyncIdleLocomotion")] = 1
        with self.assertRaisesRegex(RuntimeError,"selector lag"):
            report(self.data,"sync")

    def test_echoed_input(self):
        f = next(f for f in self.debug["frames"] if f["owner"]==2)
        self.data["tags"].append(dict(actor=f["actor"],seq=f["seq"],tag="idleChairSitting"))
        with self.assertRaisesRegex(RuntimeError,"echoed"):
            report(self.data,"sync")

    def test_missing_swing(self):
        tag = next(t for t in self.data["tags"] if t["tag"]=="weaponSwing")
        self.data["tags"].remove(tag)
        with self.assertRaisesRegex(RuntimeError,"Missing or duplicate weaponSwing"):
            report(self.data,"sync")

    def test_missing_payload(self):
        for f in self.data["animation"]["frames"]:
            for source in f["sources"]:
                if source["kind"]=="annotation" and source["name"].startswith("SoundPlay."):
                    source["name"] = "SoundPlay"
        with self.assertRaisesRegex(RuntimeError,"trigger provenance"):
            report(self.data,"sync")


class GraphBlendTest(unittest.TestCase):
    def setUp(self):
        path = OUT/"graph-blend.json"
        if not path.exists():
            self.skipTest("Run actors.py --graph-smoke blend first")
        self.data = json.loads(path.read_bytes())

    def test_receipt_clock_in_each_generation(self):
        results = report(self.data,"blend")
        frames = self.data["debug"]["frames"]
        clips = {f["seq"] for f in self.data["animation"]["frames"] if f["clip"]=="Attack2"}
        hits = {t["seq"] for t in self.data["tags"] if t["tag"]=="HitFrame"}
        for r in results:
            attack = [f for f in frames if f["graph"]==r["graph"] and f["seq"] in clips
                      and r["baseline"]<f["draw"]<=r["baseline"]+80]
            hit, = [f for f in attack if f["seq"] in hits]
            self.assertEqual(hit["step"]-min(f["step"] for f in attack),33)

    def test_late_wrapper_dispatch(self):
        inputs = [r for r in self.data["debug"]["lifetime"] if r["id"]=="inputID"]
        inputs[2]["draw"] += 2  # beyond either possible dispatch draw
        with self.assertRaisesRegex(RuntimeError,"Wrapper resolved"):
            report(self.data,"blend")


class CourseCapture(unittest.TestCase):
    def setUp(self):
        path = OUT/f"graph-{self.mode}.json"
        if not path.exists():
            self.skipTest(f"Run actors.py --graph-smoke {self.mode} first")
        self.data = json.loads(path.read_bytes())
        self.data["queries"] = [json.loads(line) for line in path.with_suffix(".jsonl").read_text().splitlines()]
        self.debug = self.data["debug"]


class GraphCourseTest(CourseCapture):
    mode = "course"

    def test_control_uses_subject_target(self):
        paths = self.debug["paths"]
        paths[1]["target"] = paths[0]["target"]
        with self.assertRaisesRegex(RuntimeError,"independent path requests"):
            report(self.data,"course")

    def test_stale_channel_and_getter(self):
        channel = next(r for r in self.debug["signals"] if r["kind"]=="channelLink" and
                       r["owner"]==2 and r["name"]=="Speed" and r["after"])
        read = next(r for r in self.debug["signals"] if r["kind"]=="actorRead" and
                    r["owner"]==2 and r["name"]=="Speed" and r["draw"]==channel["draw"])
        channel["after"] = read["before"] = read["after"] = 0
        with self.assertRaisesRegex(RuntimeError,"Channel disagrees with graph frame"):
            report(self.data,"course")

    def test_sampler_without_blend_update(self):
        for r in self.data["queries"]:
            if r["form"]==self.debug["actors"][0] and r["frame"] and "parameter" in r["frame"]:
                r["frame"]["parameter"] = 9999
        with self.assertRaisesRegex(RuntimeError,"consume previous sample"):
            report(self.data,"course")

    def test_control_walks_in_place(self):
        for r in self.data["queries"]:
            if r["form"]==self.debug["actors"][1] and r["frame"]:
                r["frame"]["position"] = [0,0,0]
        with self.assertRaisesRegex(RuntimeError,"No world travel"):
            report(self.data,"course")

    def test_direction_bound_to_turn_delta(self):
        private = self.debug["files"][1]
        names = [v["name"] for v in private["variables"]]
        link, = [b for n in private["nodes"] if n["name"]=="BSSpeedSamplerModifier"
                 for b in n["bindings"] if b["member"]=="direction"]
        link["variable"] = names.index("TurnDelta")
        with self.assertRaisesRegex(RuntimeError,"sampler direction binding"):
            report(self.data,"course")

    def test_sampler_uses_world_bearing(self):
        row = next(r for r in self.data["queries"] if r["form"]==self.debug["actors"][0] and r["goal"]>0)
        row["direction"] = .125
        with self.assertRaisesRegex(RuntimeError,"Wrong locomotion input"):
            report(self.data,"course")


class GraphAngleTest(CourseCapture):
    mode = "angle"

    def test_target_snapped_away(self):
        path = self.debug["paths"][1]
        path["targetXY"][0] = path["startXY"][0]
        with self.assertRaisesRegex(RuntimeError,"diagonal target offset"):
            report(self.data,"angle")

    def test_diagonal_travel_without_consumption(self):
        # Leave the actual displacement and every Direction query intact,
        # but omit the following blend input for non-forward samples.
        omit = set()
        for r in self.data["queries"]:
            if r["form"]!=self.debug["actors"][0]:
                continue
            m = r["frame"]
            if (m["graph"],m["step"]) in omit:
                m.pop("parameter",None)
            if .001<r["direction"]<.999:
                omit.add((m["graph"],m["step"]+1))
        with self.assertRaisesRegex(RuntimeError,"No non-forward sample consumed"):
            report(self.data,"angle")


class GraphBrakeTest(CourseCapture):
    mode = "brake"

    def test_control_starts_elsewhere(self):
        self.debug["paths"][1]["startXY"][0] += 1
        with self.assertRaisesRegex(RuntimeError,"Mismatched braking origins"):
            report(self.data,"brake")

    def test_channel_from_wrong_step(self):
        probe = next(r for r in self.debug["signals"] if r["kind"]=="braking")
        probe["key"] += 1
        with self.assertRaisesRegex(RuntimeError,"unrelated braking probe"):
            report(self.data,"brake")

    def test_getter_disagrees(self):
        probe = next(r for r in self.debug["signals"] if r["kind"]=="braking")
        probe["after"] = 0
        with self.assertRaisesRegex(RuntimeError,"Direction channel missed"):
            report(self.data,"brake")


class PrivateTransitionTest(unittest.TestCase):
    def setUp(self):
        path = OUT/"graph-private.json"
        if not path.exists():
            self.skipTest("Run actors.py --graph-smoke private first")
        self.data = json.loads(path.read_bytes())
        self.debug = self.data["debug"]
        self.edits = [s for s in self.debug["signals"] if s["kind"]=="revision"]

    def test_preview_on_peer(self):
        self.edits[0]["actor"] = self.debug["actors"][1]
        with self.assertRaisesRegex(RuntimeError,"subject only"):
            report(self.data,"private")

    def test_rejected_request_still_redirected(self):
        self.edits[1]["after"] = 0
        with self.assertRaisesRegex(RuntimeError,"rejected revision"):
            report(self.data,"private")

    def test_reported_redirect_without_nested_change(self):
        index = sources(self.debug)
        for f in self.debug["frames"]:
            if f["actor"]==self.debug["actors"][0] and f["draw"]<230:
                for n in f["nodes"]:
                    if n["source"] and index[n["source"]][1]["name"]=="Attack1Behavior":
                        n["value"] = 1
        with self.assertRaisesRegex(RuntimeError,"Wrong nested attack"):
            report(self.data,"private")

    def test_generation_changed_on_fallback(self):
        for f in self.debug["frames"]:
            if f["actor"]==self.debug["actors"][0] and f["draw"]>230:
                f["graph"] += 2
        with self.assertRaisesRegex(RuntimeError,"interrupted graph"):
            report(self.data,"private")
