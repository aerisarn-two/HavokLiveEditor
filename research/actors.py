"""Open Actors and inspect live locomotion in the inn or a stock creature batch."""
import argparse
from contextlib import ExitStack
import json
import math
from pathlib import Path
import re
import struct
import subprocess
from uuid import uuid4

from contact import decode, reference_clips, run, stage_curves
from creatures import select
from preview import ACTOR, CONTACT, GAME, LIMIT, LIMITS, LIMIT_CAPACITY, MOTION, OUT, REPLAY, ROSTER, TRIAL, sandbox
from speed import test_cell
from speed_write import Writer
from animation_write import AnimationWriter
from verify import EXE, check_ledger, observe, require


def roster(va, command, pointer):
    def word(address):
        return pointer(address) & 0xffffffff

    def text(address):
        if not address:
            return None
        value = command(f"x/s {address:#x}").strip()
        return value if value and "***" not in value and len(value) < 128 else None

    lists = pointer(va[400315])
    require(lists and lists + 0x30 in [pointer(lists+0x90+i*8) for i in range(4)],
            "Unknown process lists")
    handles = pointer(lists+0x30)
    count = word(lists+0x40)
    require(count <= word(lists+0x38) <= 65536 and count < 128 and (not count or handles),
            "High-process list outside survey bounds")
    actors = [pointer(va[403521])]
    missing = 0
    for i in range(count):
        handle = word(handles + 4*i)
        index = handle & 0xfffff
        entry = va[400622] + index*16
        bits, ref = word(entry), pointer(entry+8)
        if (not handle or not ref or not bits & (1 << 26) or (bits ^ handle) & 0x3f00000
                or word(ref+8) >> 11 != index):
            missing += 1
            continue
        actors.append(ref-0x20)
    records = {}
    for actor in actors:
        require(actor and pointer(actor) in (va[207886], va[208040]), "Unknown high actor")
        form = f"{word(actor+0x14):08X}"
        base = pointer(actor+0x40)
        npc = base and pointer(base) == va[195816]
        name = "Player" if form == "00000014" else text(pointer(base+0xe0)) if npc else None
        process = pointer(actor+0xf8)
        high = pointer(process+16) if process else None
        record = dict(name=name, base=f"{word(base+0x14):08X}" if base else None)
        if high:
            record["movement"] = text(pointer(high+0xf0))
            record["walk"], record["run"] = struct.unpack("<ff", pointer(high+0x108).to_bytes(8, "little"))
        records[form] = record
    print("Roster", {f: a["name"] for f, a in records.items()}, "unresolved handles:", missing)
    return dict(records=records, unresolved=missing, highHandles=count)


def monitor(va, command, pointer, session, inventory):
    points = {}
    for ident in (50796, 50790):
        bp = re.search(r"Breakpoint (\d+) at ", command(f"break *{va[ident]:#x}"))
        require(bp, "Camera stop unavailable")
        points[int(bp[1])] = ident
    for _ in range(12):
        response = command("cont", 100)
        hit = re.search(r"Stopped on breakpoint (\d+) at ", response)
        require(hit and int(hit[1]) in points, response[-500:])
        if int(command("print $rcx").strip(), 16) != pointer(va[400802]):
            continue
        if points[int(hit[1])] == 50796 and session[MOTION] == 1 and "start" not in inventory:
            inventory["start"] = roster(va, command, pointer)
            for i, (form, actor) in enumerate(inventory["start"]["records"].items()):
                ACTOR.pack_into(session, ROSTER + i*ACTOR.size, int(form, 16),
                                (actor["name"] or "").encode("ascii", "replace")[:43])
        elif points[int(hit[1])] == 50790 and session[CONTACT+4] == 1:
            command("bt")
            inventory["end"] = roster(va, command, pointer)
            require("start" in inventory, "Missed start roster")
            return
    raise RuntimeError("Missed survey boundary")


def verify_navigation(rows, log, plan):
    states = {}
    refs = {}
    speeds = {(p, n): speed for p, n, speed in reference_clips(plan)}
    unsampled = {p for p, _ in speeds}
    for line in log.splitlines():
        tick, opened, slot, form, graph, project, query, pin, fixed, speed, clip = line.split(maxsplit=10)
        row = rows[int(slot)]
        require(row["seq"] == int(slot) and row["form"] == f"{int(form):08X}" and row["project"] == project
                and row["frame"]["graph"] == int(graph) and ("sampled" in row) == bool(int(query)),
                f"Inspector bound to wrong update: {line}")
        states[int(tick)] = (bool(int(opened)), int(graph), int(pin), project)
        if project in unsampled and int(opened):
            require(not int(query) and "actorEdit" not in row, "Unexpected sampler on reference graph")
            refs[int(tick)] = (project, int(graph), clip, float(speed), bool(int(fixed)))
            if not int(fixed):
                current = row["frame"].get("clip")
                expected = speeds.get((project, current), -1)
                require(math.isclose(float(speed), expected, rel_tol=1e-6) and
                        clip == (current if expected >= 0 else "-"), f"Wrong clip reference: {line}")
    require(not states[25][0] and states[45][0] and states[45][1] == states[35][1] != states[25][1],
            "Enter did not open the highlighted graph")
    require(states[85][0] and states[85][2] == states[45][1] != states[85][1],
            "Switching actors lost the pinned graph")
    require(not states[265][0] and states[295][0] and states[295][1] == states[85][1],
            "Mouse did not reopen the third graph after Backspace")
    print("Verified Enter, pin, switch, close and click:", sorted({v[3] for v in states.values() if v[0]}))
    if any(r["project"] in unsampled for r in rows):
        project, graph, clip, speed, fixed = refs[475]
        require(fixed and math.isclose(speed, speeds[project, clip], rel_tol=1e-6)
                and refs[495][:3] == (project, graph, clip) and refs[495][4]
                and math.isclose(refs[495][3], speed + 0.5, rel_tol=1e-6)
                and refs[525][:2] == (project, graph) and not refs[525][4],
                "Reference selection, speed adjustment or follow reset failed")
        print(f"Verified {project} reference: {clip} {speed:.3f} -> {refs[495][3]:.3f} -> follow")
    hits = [r for r in rows if r.get("sampled") != r.get("effective")]
    for r in hits:
        edit = r["actorEdit"]
        require(r["form"] == edit["form"] and r["frame"]["graph"] == edit["graph"] and
                r["frame"]["after"] == r["effective"], "Edit leaked or not stored")
    if hits:
        last = hits[-1]
        require(any(r["form"] == last["form"] and r["frame"] and r["frame"]["graph"] == last["frame"]["graph"]
                    and "sampled" in r and "actorEdit" not in r and r["sampled"] == r["effective"]
                    for r in rows[last["seq"]+1:]), "No stock query after reset")
        print(f'Verified {len(hits)} stored changes on {last["project"]} {last["form"]} and stock after reset')
    else:
        print("No moving segment hit during preview")


def limit_reads(session):
    count, = struct.unpack_from("<I", session, LIMITS)
    require(count <= LIMIT_CAPACITY, "Movement trace overflow")
    for i in range(count):
        ready, draw, actor, movt, target, key, *values = LIMIT.unpack_from(
            session, LIMITS + 4 + i*LIMIT.size)
        require(ready, "Unpublished controller read")
        yield dict(draw=draw, actor=f"{actor:08X}", movt=f"{movt:08X}", target=f"{target:08X}",
                   key=f"{key:08X}", scale=values[:8], stock=values[8:16], returned=values[16:])


def verify_limits(data, trial):
    reads = data["limits"]
    changed = {}
    controls = 0
    for i, read in enumerate(reads):
        scale = read["scale"]
        expected = read["stock"].copy()
        if any(scale):
            require(all(250 <= n <= 2000 for n in scale), "Invalid movement revision")
            if read["actor"] == read["target"] and read["movt"] == read["key"]:
                for j in range(0, 8, 2):
                    walk, run = [expected[k] * scale[k]/1000 for k in (j, j+1)]
                    if walk <= run:
                        expected[j:j+2] = [walk, run]
            else:
                controls += 1
        require(all(math.isclose(a, b, rel_tol=2e-7) for a, b in zip(expected, read["returned"])),
                f"Movement override mismatch: {read}")
        if read["stock"] != read["returned"]:
            changed[read["actor"]] = i
    restored = {actor for actor, i in changed.items()
                if any(r["actor"] == actor and r["movt"] == reads[i]["movt"] and r["stock"] == r["returned"]
                       and not any(r["scale"]) for r in reads[i+1:])}
    print(f"MOVT: {len(reads)} reads, {controls} controls, {len(changed)} actors changed, "
          f"{len(restored)} with stock reads after undo")
    for actor, i in changed.items():
        read = reads[i]
        name = data["roster"].get(actor, {}).get("project", actor)
        print(f'{name} {read["movt"]} forward: {read["stock"][4:6]} -> {read["returned"][4:6]}',
              "restored" if actor in restored else "no later stock read")
    if trial:
        require(controls and any(a != "00000014" for a in restored), "Missing NPC edit, bystander or undo")
    return controls


def gallery_frames(rows, directory):
    from PIL import Image
    directory.mkdir(exist_ok=True)
    frames = {}
    for line in (GAME / "hle-gallery.log").read_text().splitlines():
        graph, form, project, slot, tick, score, draw, movt = line.split()
        row = rows[int(slot)]
        require(row["seq"] == int(slot) and row["form"] == f"{int(form):08X}" and row["project"] == project
                and row["frame"]["graph"] == int(graph), f"Screenshot identity mismatch: {line}")
        frames[project] = dict(graph=int(graph), actor=row["form"], slot=int(slot), tick=int(tick),
                               score=int(score), draw=int(draw), movt=f"{int(movt):08X}")
    for project, frame in frames.items():
        with Image.open(GAME / f'hle-graph-{frame["graph"]}.dds') as image:
            require(re.fullmatch(r"[a-zA-Z0-9_]+", project), "Unexpected project name")
            image.convert("RGB").save(directory / f"{project}.png", compress_level=2)
    return frames


def capture(args, name, writer=None, cold=False, *, gait=None, rigs=None, animation=None, sets=None, reload=None, graph=None):
    inventory = {}
    creatures = args.creatures or args.project
    cell = "QASmoke" if creatures else "WhiterunBanneredMare"
    save_name = "HLEGraph"+uuid4().hex[:16] if graph and graph.smoke in ("world","cross-save") else None
    with sandbox() as session, test_cell(loose=bool(writer or animation), cell=cell,
                                          gait=bool(gait or animation),save_name=save_name,
                                          fixed_step=bool((cold and gait and rigs) or (reload and args.reload_smoke=="event") or
                                                          (graph and (graph.clock or args.graph_smoke or hasattr(graph,"control"))))), ExitStack() as stack:
        if animation:
            if graph:
                animation.stage(9)
                graph.stage(session)
                if save_name:
                    (GAME/"hle-graph-save.txt").write_text(save_name)
            elif reload:
                reload.stage(session,5 if cold else getattr(args,"reload_trial",0))
                if not cold:
                    stack.enter_context(reload.serve(session))
            elif sets:
                manifest = sets.stage_project(animation)
                if args.edit_sets and not cold:
                    stack.enter_context(sets.serve(session,args.set_edit_smoke))
                animation.stage(7 if args.combat else 2 if args.set_smoke else 0)
            elif args.travel_smoke:
                animation.stage(6 if cold else 5)
            else:
                animation.stage(2 if cold else getattr(args, "event_trial", int(args.animation_smoke)))
            struct.pack_into("<I", session, CONTACT+TRIAL.size-4, 2436)
            if not cold and not sets and not reload and not graph:
                stack.enter_context(animation.serve(session))
        if writer:
            writer.stage()
            if not cold:
                stack.enter_context(writer.serve(session))
        plan = stage_curves(writer.source if writer else getattr(graph,"source",None))
        if gait:
            require((not writer or (cold and rigs and writer.loose and not args.preview)) and
                    not args.curve_smoke, "Gait trial requires natural queries and no save target")
            (GAME / ("hle-gait-stock.request" if args.stock else "hle-gait.request")).touch()
            struct.pack_into("<I", session, CONTACT+TRIAL.size-4, 2435 if rigs else 2434)
            struct.pack_into("<f", session, CONTACT+16, args.fraction)
            struct.pack_into("<f", session, CONTACT+20, args.limit)
            if rigs:
                p = args.fit
                struct.pack_into("<f", session, CONTACT+24, p["y"] if p else args.pace)
                if args.preview:
                    (GAME/"hle-fit.request").write_text(f'{p["state"]} {p["point"]}\n')
        if args.curve_smoke:
            (GAME / ("hle-curve-cold.request" if cold else "hle-curve-smoke.request")).touch()
            struct.pack_into("<I", session, CONTACT+TRIAL.size-4, 2433)
        if args.smoke:
            (GAME / "hle-actors-smoke.request").touch()
        if args.movt_smoke:
            (GAME / "hle-movt-smoke.request").touch()
        if args.gallery:
            (GAME / "hle-gallery.request").touch()
        if args.screenshot and not cold:
            (GAME / "hle-shot.request").touch()
        if creatures:
            if gait:
                available = {a["project"]: a for a in select(plan)}
                if rigs:
                    from preview import RIGS, MARKER
                    require(args.stock and len(rigs) <= 9, "Invalid course")
                    group = [available[p] for p in rigs]
                    for i, (project, markers) in enumerate(rigs.items()):
                        addr = RIGS + i*(32+8*MARKER.size)
                        require(len(markers) <= 8 and len(project) < 32, "Invalid rig")
                        struct.pack_into("<32s", session, addr, project.encode())
                        for j, (bone, parent, offset) in enumerate(markers):
                            require(max(len(bone), len(parent)) < 64, "Long bone name")
                            MARKER.pack_into(session, addr+32+j*MARKER.size, bone.encode(), parent.encode(), *offset)
                    group.append(available[gait])
                else:
                    group = [available["HorseProject"], available[gait]]
            elif args.project:
                if graph and graph.base:
                    group = [graph.base]*2
                else:
                    group = [a for a in select(plan) if a["project"].casefold() == args.project.casefold()] * 2
                require(len(group) == 2, f"Unknown creature project: {args.project}")
                if graph and getattr(graph,"opponents",None):
                    require(hasattr(graph,"control") and not graph.course and len(graph.opponents)<=8,
                            "Expected a live pair and up to eight separate opponents")
                    group += graph.opponents
                if graph and graph.course:
                    target, = [a for a in select(plan) if a["project"]=="ChickenProject"]
                    group += [target,target]
                if sets and args.combat:
                    group[1], = [a for a in select(plan) if a["project"] == "DeerProject"]
                    if args.set_edit_smoke and not cold:
                        group *= 2  # A second horse shares the race map but must keep stock reach.
            else:
                group = list(select(plan))[(args.creatures-1)*8:args.creatures*8]
            struct.pack_into("<I", session, CONTACT, 7)
            for i, actor in enumerate(group):
                local, master = actor["form"].split(":")
                ACTOR.pack_into(session, ROSTER+i*ACTOR.size, int(local, 16), master.encode())
            def watch(va, command, pointer):
                bp = re.search(r"Breakpoint (\d+) at ", command(f"break *{va[63823]:#x}"))
                require(bp and f"Stopped on breakpoint {bp[1]} at " in command("cont", 80), "Missing first query")
                require(session[16] == 1, f"Actor plugin startup failed: status {session[16]}")
                command(f"delete break {bp[1]}")
                if graph and graph.course:
                    from graph_course import trace_course
                    graph.paths = trace_course(va,command,pointer,session)
                    return
                if graph and graph.lifetime_probe:
                    from graph_lifetime import trace
                    graph.lifetime = trace(va,command,pointer,session,graph.candidate,args.graph_smoke)
                    return
                if (reload and reload.project=="DeerProject") or (graph and args.graph_smoke=="bear"):
                    from hkx_reload import quiet_pair
                    quiet_pair(va,command,pointer)
                if sets and args.set_edit_smoke:
                    from combat_probe import trace
                    manifest["combat"] = trace(va,command,pointer,session,"moving")
                    return
                if animation and (args.animation_smoke or args.event_smoke or args.travel_smoke or (graph and args.graph_smoke)):
                    attack = "attackStart_AttackLeft1" if args.travel_smoke else "attackStart_Attack2"
                    if args.graph_smoke in ("transition","branch","reference"):
                        attack = "HLE_Attack2"
                    event = re.search(r"Breakpoint (\d+) at ", command(f"break *{va[38048]:#x}"))
                    require(event, "Missing graph notification breakpoint")
                    for _ in range(40):
                        require(f"Stopped on breakpoint {event[1]} at " in command("cont", 80), "Missing graph notification")
                        tag = pointer(int(command("print $rdx").strip(), 16))
                        if tag and attack in command(f"x/s {tag:#x}"):
                            require("havokliveeditor" in command("bt").lower(), "Unexpected attack caller")
                            break
                    else:
                        raise RuntimeError("Missed the requested attack event")
                    command(f"delete break {event[1]}")
                    if args.graph_smoke=="private":
                        from graph_lifetime import trace_choice
                        trace_choice(va,command,pointer)
                if gait and args.stop_path:
                    path = re.search(r"Breakpoint (\d+) at ", command(f"break *{va[37893]:#x}"))
                    require(path and f"Stopped on breakpoint {path[1]} at " in command("cont", 80), "Missing path request")
                    require("startCourse" in command("bt"), "Unexpected path caller")
                    for i, register in enumerate(("rcx", "rdx")):
                        actor = int(command(f"print ${register}").strip(), 16)
                        form, _ = ACTOR.unpack_from(session, ROSTER+i*ACTOR.size)
                        require((pointer(actor+0x14) & 0xffffffff) == form, "Wrong path reference")
                    player = pointer(va[403521])
                    print("Verified 37893 path request; player yaw", struct.unpack("<f", struct.pack("<I", pointer(player+0x50)&0xffffffff))[0])
                    command(f"delete break {path[1]}")
                if graph and hasattr(graph,"control"):
                    graph.control(va,command,pointer,session)
                else:
                    run(va, command, pointer, session, False)
            addresses = check_ledger()
            if graph and graph.smoke=="mount":
                from graph_sync import check_sync_names
                from verify import PE
                check_sync_names(PE(EXE),addresses)
            observe(addresses, watch, log_name=name + ".log")
            for i, actor in enumerate(group):
                form, _ = ACTOR.unpack_from(session, ROSTER+i*ACTOR.size)
                inventory[f"{form:08X}"] = actor
        else:
            struct.pack_into("<I", session, CONTACT, 4)
            observe(check_ledger(), lambda *a: monitor(*a, session, inventory), log_name=name + ".log")
        rows, data = decode(session)
        require(data["done"] == 1 and data["draws"], "Actor UI did not run")
        data["roster"] = inventory
        if graph:
            data["debug"] = graph.decode(session)
            if graph.course or graph.rebind or args.graph_smoke in ("sync","blend","mount","branch-private","reference-private"):
                forms = {r["seq"]:r["form"] for r in rows}
                for tag in data["tags"]:
                    tag["actor"] = forms[tag["seq"]]
            if graph.course:
                data["debug"].update(paths=graph.paths, assets=graph.assets)
            if graph.lifetime_probe:
                data["debug"]["lifetime"] = graph.lifetime
                if graph.smoke=="mount":
                    data["debug"]["riders"] = graph.riders
                if graph.rebind or graph.smoke=="reference-private":
                    data["debug"]["privateManifest"] = graph.private_manifest
                if hasattr(graph,"assets"):
                    data["debug"]["assets"] = graph.assets
        if reload:
            from idle_probe import builds, roster as pair
            from idle_reload import rows as hkx_rows
            from preview import RELOAD, RELOAD_COMMAND
            stack.close()
            data["reload"] = dict(builds=builds(),actors=pair(session),entry=reload.entry,bone=reload.bone,
                                  users=reload.users,changes=reload.changes,saved=reload.saved,
                                  samples=list(hkx_rows(session)),mailbox=struct.unpack_from("<4I",session,RELOAD),
                                  command=struct.unpack_from("<4I",session,RELOAD_COMMAND),
                                  result=session[RELOAD_COMMAND+16:RELOAD_COMMAND+176].partition(b"\0")[0].decode())
        if sets:
            from set_inspector import observations
            from preview import SET_SAVE, SET_RESULT
            if args.edit_sets and not cold:
                stack.close()  # Drain the save worker before serializing its final status.
                manifest["result"] = session[SET_RESULT:SET_RESULT+128].partition(b"\0")[0].decode("ascii")
                manifest["saved"] = sets.hash if sets.revision else None
            manifest["status"] = session[SET_SAVE]
            data["sets"] = manifest | observations()
        if animation:
            data["animation"] = dict(source=str(animation.source), deltas=list(animation.deltas(session)),
                                     frames=list(animation.frames(session)), clips=animation.clips)
        if rigs:
            data["rigs"] = rigs
        if writer:
            data["source"] = str(writer.source)
        data["limits"] = list(limit_reads(session))
        data["graphOnly"] = [r for r in rows if "sampled" not in r]
        if args.gallery:
            data["gallery"] = gallery_frames(rows, OUT / name)
        (OUT / (name + ".json")).write_text(json.dumps(data, allow_nan=False))
        (OUT / (name + ".jsonl")).write_text("".join(json.dumps(r, allow_nan=False) + "\n"
                                                     for r in rows if "sampled" in r))
        if args.screenshot and not cold:
            from PIL import Image
            with Image.open(GAME / "hle-frame.dds") as image:
                image.save(OUT / (name + ".png"))
        if args.smoke:
            log = (GAME / "hle-actors.log").read_text()
            (OUT / (name + "-selection.log")).write_text(log)
            verify_navigation(rows, log, plan)


def replay_capture(name, movt=False):
    data = json.loads((OUT / (name + ".json")).read_bytes())
    if "limits" in data:
        verify_limits(data, movt)
    source = ["--cache", data["source"]] if "source" in data else []
    trace = OUT / (name + ".jsonl")
    subprocess.run(["dotnet", str(REPLAY), str(EXE.parent / "Data"), *source, str(trace)], check=True)
    return trace


def horse_check(trace, cold=False):
    rows = [r for line in trace.read_text().splitlines() if (r := json.loads(line))["project"] == "HorseProject"]
    forms = {r["form"] for r in rows}
    require(len(forms) == 2 and all(r["enabled"] and r["state"] == 60 and r["direction"] == 0
            and r["goal"] == 277.07391357421875 and r["frame"]["after"] == r["effective"] for r in rows),
            "Missing controlled horse graph writes")
    if cold:
        require(all("revision" not in r and "actorEdit" not in r and r["sampled"] == r["effective"]
                    for r in rows), "Unexpected cold override")
    else:
        local = [r for r in rows if "actorEdit" in r]
        require(local, "No drag preview")
        selected = local[0]["actorEdit"]["form"]
        phases = []
        for r in local:
            e = r["actorEdit"]
            require(e["form"] == selected and e["point"] == 12 and e["heading"] == 0 and
                    (r["effective"] != r["sampled"]) == (r["form"] == selected and e["x"] != 275.5),
                    "Wrong target, point or bystander change")
            if not phases or phases[-1][0] != e["x"]:
                phases.append((e["x"], set()))
            phases[-1][1].add(r["form"])
        require(phases == [(273, forms), (270, forms), (275.5, forms), (270, forms)],
                f"Drag/undo/redo failed: {phases}")
        cancelled = max(r["seq"] for r in local if r["actorEdit"]["x"] == 273)
        next_drag = min(r["seq"] for r in local if r["actorEdit"]["x"] == 270)
        require({r["form"] for r in rows if cancelled < r["seq"] < next_drag and "actorEdit" not in r and
                 r["sampled"] == r["effective"]} == forms, "Cancel failed to restore both horses")
        rows = [r for r in rows if r.get("revision") == 1]
        require({r["form"] for r in rows} == forms and all("actorEdit" not in r and
                r["sampled"] == 282.976318359375 and r["effective"] != r["sampled"] for r in rows),
                "Missing shared edits")
    values = {r["effective"] for r in rows}
    require(len(values) == 1, "Inconsistent horse result")
    print("Cold" if cold else "Shared", len(rows), "graph writes on", forms, "value", values)
    return values.pop()


def curve_trial(args):
    args.project = "HorseProject"
    root = OUT / "speed-history" / uuid4().hex
    data = root / "Data"
    data.mkdir(parents=True)
    writer = Writer(data, root / "edit")
    capture(args, "curve-edit", writer)
    require(writer.revision == 1, "Expected exactly one completed UI save")
    live = horse_check(replay_capture("curve-edit"))
    restored = Writer(data, root / "cold")
    require(restored.loose and restored.hash == writer.hash, "Saved cache missing or changed")
    capture(args, "curve-cold", restored, cold=True)
    require(horse_check(replay_capture("curve-cold"), cold=True) == live, "Cold load differs from preview")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--creatures", type=int, choices=range(1, 7), help="QASmoke creature group")
    selection.add_argument("--project", help="place two test actors from a creature project, e.g. HorseProject")
    parser.add_argument("--actor-base",help="direct NPC FormKey for --inspect-graph, e.g. 023ABE:Skyrim.esm")
    parser.add_argument("--graph-plugin",action="append",default=[],
                        help="additional installed, active plugin in load order for --actor-base (repeatable)")
    parser.add_argument("--edit-speeddata", action="store_true", help="enable Save to SpeedData in the installed Data folder")
    parser.add_argument("--edit-animationdata", action="store_true", help="edit a --project clip in installed AnimationData")
    parser.add_argument("--reload-hkx", metavar="CLIP", help="actor-local HKX preview and explicit shared save")
    working = parser.add_mutually_exclusive_group()
    working.add_argument("--export", type=Path, help="export a new editable HKX without starting Skyrim")
    working.add_argument("--watch", type=Path, help="watch this working HKX outside Data")
    parser.add_argument("--inspect-sets", action="store_true", help="inspect AnimationSetData for --project")
    parser.add_argument("--edit-sets", action="store_true", help="preview MovingAttack in combat and save to installed SetData")
    parser.add_argument("--combat", action="store_true", help="use a deer target for the SetData inspector")
    tests = parser.add_mutually_exclusive_group()
    tests.add_argument("--inspect-graph", action="store_true", help="inspect live nodes for --project")
    tests.add_argument("--graph-smoke", choices=("horse","bear","step","lifetime","transition","branch","branch-private","reference","reference-private","replace","private","stage","swap","sync","blend","course","angle","brake","slots","slots-stock","rebind","camera","world","cross-save","mount"),
                       help="trace paired Attack2 transitions, horse graph recreation or a new HKX edge")
    tests.add_argument("--reload-smoke", choices=("pose","duration","event","motion"),
                       help="verify one HKX change, save and cold-load in disposable Data")
    tests.add_argument("--smoke", action="store_true", help="exercise actor selection automatically")
    tests.add_argument("--movt-smoke", action="store_true", help="preview and undo actor movement limits")
    tests.add_argument("--curve-smoke", action="store_true", help="drag, save and cold-load in a disposable two-horse trial")
    tests.add_argument("--animation-smoke", action="store_true", help="replay Horse Attack2 in disposable Data")
    tests.add_argument("--event-smoke", action="store_true", help="save a horse annotation and behavior trigger, then reload")
    tests.add_argument("--travel-smoke", action="store_true", help="compare two bear attacks sharing a movement block")
    tests.add_argument("--set-smoke", choices=["stock","omit","split","hands","paired","moving"],
                       help="verify the SetData inspector in disposable HorseProject Data")
    tests.add_argument("--set-edit-smoke", action="store_true", help="preview, undo, save and reload MovingAttack in temporary Data")
    parser.add_argument("--screenshot", action="store_true", help="save a frame under build/havok-live")
    parser.add_argument("--gallery", action="store_true", help="capture every project in a MOVT trial")
    args = parser.parse_args()
    if (args.actor_base or args.graph_plugin) and not (args.inspect_graph and args.actor_base and not args.offline):
        parser.error("Use --actor-base and optional --graph-plugin with live --inspect-graph")
    if args.inspect_graph or args.graph_smoke:
        if any((args.inspect_sets,args.edit_sets,args.combat,args.edit_animationdata,args.edit_speeddata,
                args.creatures,args.gallery,args.reload_hkx,args.watch,args.export)):
            parser.error("Use a dedicated graph session")
        if args.graph_smoke:
            if args.project:
                parser.error("--graph-smoke selects its own pair")
            args.project = "BearProject" if args.graph_smoke=="bear" else "HorseProject"
        elif not args.project or not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_ -]{0,30}",args.project) or args.project.lower() in (
                "defaultmale","defaultfemale","firstperson"):
            parser.error("Use --project CREATURE --inspect-graph")
        from graph_trace import trial
        trial(args,capture)
        raise SystemExit(0)
    if args.reload_hkx or args.reload_smoke or args.watch or args.export:
        if any((args.inspect_sets,args.edit_sets,args.set_smoke,args.set_edit_smoke,args.combat,args.edit_animationdata,
                args.edit_speeddata,args.smoke,args.movt_smoke,args.curve_smoke,args.animation_smoke,args.event_smoke,
                args.travel_smoke,args.creatures,args.gallery)):
            parser.error("Use a dedicated HKX session")
        if args.reload_smoke:
            if args.project or args.reload_hkx or args.watch or args.export:
                parser.error("--reload-smoke selects its own actors and temporary Data")
            from reload_trial import trial
            trial(args,capture)
            raise SystemExit(0)
        if (not args.project or not args.reload_hkx or args.offline or not (args.watch or args.export)
                or not re.fullmatch(r"[a-zA-Z0-9_]+",args.project)
                or args.project.lower() in ("defaultmale","defaultfemale","firstperson")):
            parser.error("Use --project CREATURE --reload-hkx CLIP (--export NEW | --watch FILE)")
        from hkx_reload import Reload
        animation = AnimationWriter(EXE.parent/"Data",OUT/"hkx-history"/uuid4().hex,args.project)
        editor = Reload(animation,args.reload_hkx,args.export or args.watch)
        print(editor.key,editor.entry,editor.bone,editor.users)
        if editor.shared:
            print("Cross-project animation: local preview only; shared save and event retiming disabled.")
        if args.export:
            with args.export.open("xb") as out:
                out.write(editor.raw)
        else:
            require(args.watch.is_file() and not args.watch.is_symlink(),"Expected a working HKX")
            capture(args,"actors-"+args.project+"-hkx",animation=animation,reload=editor)
        raise SystemExit(0)
    if args.inspect_sets or args.edit_sets or args.set_smoke or args.set_edit_smoke or args.combat:
        if (args.edit_animationdata or args.edit_speeddata or args.creatures or args.smoke or args.movt_smoke or
                args.curve_smoke or args.animation_smoke or args.event_smoke or args.travel_smoke or args.gallery):
            parser.error("Use a dedicated SetData session")
        if args.set_edit_smoke:
            if args.project or args.inspect_sets or args.edit_sets or args.combat:
                parser.error("--set-edit-smoke selects its own actors and temporary Data")
            from set_trial import trial
            args.project, args.combat, args.edit_sets = "HorseProject", True, True
            trial(args,capture)
            raise SystemExit(0)
        if args.edit_sets:
            if args.inspect_sets or args.set_smoke or args.offline or not args.project or args.project.casefold() in (
                    "defaultmale","defaultfemale","firstperson"):
                parser.error("--edit-sets requires a dedicated interactive creature --project session")
            args.inspect_sets = args.combat = True
        if args.set_smoke:
            if args.project or args.inspect_sets or args.combat:
                parser.error("--set-smoke selects its own actors and trial")
            from set_inspector import trial, verify_trial
            args.project = "HorseProject"
            args.combat = args.set_smoke in ("stock","moving")
            name = "inspector-"+args.set_smoke
            if not args.offline:
                with trial(args.set_smoke) as (source,animation):
                    capture(args,name,animation=animation,sets=source)
            verify_trial(name,args.set_smoke)
            raise SystemExit(0)
        if not args.inspect_sets or not args.project or (args.offline and args.combat):
            parser.error("Use --project NAME --inspect-sets [--combat | --offline]")
    if args.gallery and not (args.movt_smoke and args.creatures):
        parser.error("--gallery requires --movt-smoke --creatures N")
    if args.edit_speeddata and (args.smoke or args.movt_smoke or args.curve_smoke or args.offline or
                                args.edit_animationdata or args.animation_smoke or args.event_smoke or args.travel_smoke):
        parser.error("--edit-speeddata is for interactive sessions only")
    if args.edit_animationdata and (not args.project or args.smoke or args.movt_smoke or args.curve_smoke or
                                    args.offline or args.animation_smoke or args.event_smoke or args.travel_smoke):
        parser.error("--edit-animationdata requires an interactive --project session")
    if args.travel_smoke:
        if args.creatures or args.project:
            parser.error("--travel-smoke uses its own live bear pair")
        from animation_trial import travel_trial
        travel_trial(args, capture)
        raise SystemExit(0)
    if args.event_smoke:
        if args.creatures or args.project:
            parser.error("--event-smoke uses its own live horse pair")
        from animation_trial import event_trial
        event_trial(args, capture)
        raise SystemExit(0)
    if args.animation_smoke:
        if args.creatures or args.project:
            parser.error("--animation-smoke uses its own live horse pair")
        from animation_trial import trial
        trial(args, capture)
        raise SystemExit(0)
    if args.curve_smoke:
        if args.creatures or args.project or args.offline:
            parser.error("--curve-smoke uses its own live horse pair")
        curve_trial(args)
        raise SystemExit(0)
    name = "actors" + (f"-{args.creatures}" if args.creatures else "") + ("-smoke" if args.smoke else "")
    if args.project:
        if not re.fullmatch(r"[a-zA-Z0-9_]+", args.project):
            parser.error("Expected a project name")
        name += "-" + args.project
    if args.movt_smoke:
        name += "-movt"
    if args.gallery:
        name += "-gallery"
    if args.inspect_sets:
        name += "-sets"
        if args.offline:
            from set_inspector import replay_requests
            replay_requests(json.loads((OUT/(name+".json")).read_bytes())["sets"])
            raise SystemExit(0)
    if not args.offline:
        writer = Writer(EXE.parent / "Data", OUT / "speed-history" / uuid4().hex) if args.edit_speeddata else None
        animation = None
        sets = None
        if args.inspect_sets:
            from set_inspector import SetSource
            root = OUT/"set-history"/uuid4().hex
            sets = SetSource(EXE.parent/"Data",root/"sets")
            animation = AnimationWriter(EXE.parent/"Data",root/"animation",args.project)
        elif args.edit_animationdata:
            animation = AnimationWriter(EXE.parent / "Data", OUT / "animation-history" / uuid4().hex, args.project)
            name += "-animation"
        capture(args, name, writer, animation=animation, sets=sets)
    replay_capture(name, args.movt_smoke)
