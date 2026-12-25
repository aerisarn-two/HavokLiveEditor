"""Disposable AE 1.7.104 SKSE probe: one stock NPC, one point, A/B/undo."""
import argparse
from contextlib import contextmanager
import json
import mmap
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess

from speed import test_cell
from verify import BUILD, DB, EXE, check_ledger, observe, require

OUT = BUILD / "havok-live"
GAME = OUT / "game"
REPLAY = Path(__file__).parent / "Replay/bin/Release/net9.0/Replay.dll"
SAMPLE = struct.Struct("<IIIIiffff32s")
HEADER = 336
CAPACITY = 8192
MOTION = HEADER + CAPACITY * SAMPLE.size
FRAME = struct.Struct("<6I8f")
CLIP = struct.Struct("<48s3I7f")
GENERATED = struct.Struct("<I5f")
STRIDE = FRAME.size + 2 * CLIP.size + GENERATED.size
CONTACT = MOTION + 8 + CAPACITY * STRIDE
TRIAL = struct.Struct("<4I5fI")
POSE = struct.Struct("<2I16f")
EVENT = struct.Struct("<II56s")
EVENTS = CONTACT + TRIAL.size + CAPACITY * POSE.size
APPLIED = EVENTS + 512 * EVENT.size
ROSTER = APPLIED + 4 * CAPACITY
ACTOR = struct.Struct("<I44s")
ACTOR_EDIT = struct.Struct("<IIIiff")
EDITS = ROSTER + 128 * ACTOR.size
LIMITS = EDITS + CAPACITY * ACTOR_EDIT.size
LIMIT = struct.Struct("<6I8H16f")
LIMIT_CAPACITY = 131072
REVISIONS = LIMITS + 4 + LIMIT_CAPACITY * LIMIT.size
SAVE = REVISIONS + 4*CAPACITY
SAVE_REQUEST = struct.Struct("<II32sIIIffff")
SAVE_LABEL = SAVE + SAVE_REQUEST.size
SAVE_RESULT = SAVE_LABEL + 256
RIGS = SAVE_RESULT + 128
MARKER = struct.Struct("<64s64s3f")
SUPPORTS = RIGS + 10*(32 + 8*MARKER.size)
SUPPORT = struct.Struct("<II24f")
ANIMATION = SUPPORTS + CAPACITY * SUPPORT.size
ANIM_REQUEST = struct.Struct("<5I2f")
ANIM_COUNT = ANIMATION + ANIM_REQUEST.size + 256 + 128
DELTA = struct.Struct("<5I12f2I3f")
LIVE = ANIM_COUNT + 4 + CAPACITY * DELTA.size
LIVE_HEADER = struct.Struct("<6I4f")
LIVE_SOURCE = struct.Struct("<3If64s")
LIVE_SIZE = LIVE_HEADER.size + 24*LIVE_SOURCE.size
SET_SAVE = LIVE + CAPACITY * LIVE_SIZE
SET_REQUEST = struct.Struct("<10I32s128s128s512s")
SET_RESULT = SET_SAVE + SET_REQUEST.size + 256
RELOAD = SET_RESULT + 128
RELOAD_POSE = RELOAD + 32
RELOAD_ROWS = RELOAD_POSE + 32*1024*1024
RELOAD_SAMPLE = struct.Struct("<5I3f3I5f")
RELOAD_META = RELOAD_ROWS + CAPACITY*RELOAD_SAMPLE.size
RELOAD_CHANGE = struct.Struct("<2f96s")
RELOAD_COMMAND = RELOAD_META + 20 + 128*RELOAD_CHANGE.size + 160
GRAPH = RELOAD_COMMAND + 176
GRAPH_FRAME = struct.Struct("<9I")
GRAPH_NODE = struct.Struct("<5I2if")
GRAPH_STRIDE = GRAPH_FRAME.size + 128*GRAPH_NODE.size + 256*4
GRAPH_SIGNALS = GRAPH + 16 + CAPACITY*GRAPH_STRIDE
GRAPH_SIGNAL = struct.Struct("<6I3i2f100s")
PROJECT = "DefaultFemale"


@contextmanager
def sandbox():
    # Never merge into an existing directory, including a previous interrupted probe.
    GAME.mkdir()
    try:
        plugins = GAME / "Data/SKSE/Plugins"
        plugins.mkdir(parents=True)
        for path in EXE.parent.iterdir():
            if path == EXE or path.suffix.lower() == ".dll":
                (GAME / path.name).symlink_to(path)
            elif path.suffix.lower() in (".ini", ".ccc"):
                shutil.copyfile(path, GAME / path.name)
        for path in (EXE.parent / "Data").iterdir():
            if path.suffix.lower() in (".bsa", ".esm", ".esl", ".esp") or path.name == "Video":
                (GAME / "Data" / path.name).symlink_to(path)
        for dll in (BUILD / "commonlib-debug").glob("*.dll"):
            (GAME / dll.name).symlink_to(dll)
        (plugins / DB.name).symlink_to(DB)
        dll = OUT / "native/HavokLiveEditor.dll"
        require(dll.is_file(), "Run bash HavokLiveEditor/build.sh first")
        (plugins / dll.name).symlink_to(dll)
        with (GAME / "hle-session.bin").open("x+b") as f:
            f.truncate(GRAPH_SIGNALS + 16384*GRAPH_SIGNAL.size)
            with mmap.mmap(f.fileno(), 0) as session:
                session[:4] = b"HLEJ"
                os.environ["HLE_SANDBOX"] = "1"
                yield session
    finally:
        os.environ.pop("HLE_SANDBOX", None)
        shutil.rmtree(GAME)


def frame_at(session, index):
    offset = MOTION + 8 + index * STRIDE
    ready, variable, ladder, active, graph, step, dt, before, after, x, y, z, parameter, weight = \
        FRAME.unpack_from(session, offset)
    if not ready:
        return None
    frame = dict(graph=graph, step=step, dt=dt, position=[x, y, z])
    if variable != 0xffffffff:
        frame.update(variable=variable, before=before, after=after)
    if session[CONTACT] in (4, 6, 7):
        clip = offset + FRAME.size + (CLIP.size if ladder == 2 else 0)
        name, binding, _, _, _, playback, _, local, *_ = CLIP.unpack_from(session, clip)
        if name[0]:
            frame.update(clip=name.partition(b"\0")[0].decode("ascii"), binding=binding,
                         playback=playback, local=local)
    if ladder:
        frame.update(parameter=parameter, active=active, weight=weight)
    if ladder == 2:
        frame["clips"] = []
        for i in range(2):
            name, binding, flags, reference, knot, rate, control, local, *root = CLIP.unpack_from(
                session, offset + FRAME.size + i * CLIP.size)
            frame["clips"].append(dict(name=name.partition(b"\0")[0].decode("ascii"), binding=binding,
                                       flags=flags, reference=None if reference == 0xffffffff else bool(reference),
                                       knot=knot, playback=rate, control=control, time=local, root=root))
        generated, value, weight, *root = GENERATED.unpack_from(session, offset + STRIDE - GENERATED.size)
        if generated:
            frame["output"] = dict(parameter=value, weight=weight, root=root)
    return frame


def samples(session, newest=False, start=0):
    count, drops, status = struct.unpack_from("<III", session, 8)
    require(status == 1 and not drops and count <= CAPACITY, f"Plugin status={status}, drops={drops}, samples={count}")
    for i in (reversed(range(start, count)) if newest else range(start, count)):
        ready, phase, actor, gate, state, direction, goal, baseline, effective, project = SAMPLE.unpack_from(
            session, HEADER + i * SAMPLE.size)
        if ready:
            row = dict(seq=i, phase=phase, form=f"{actor:08X}", player=actor == 0x14, enabled=bool(gate),
                       project=project.partition(b"\0")[0].decode("ascii"), state=state, direction=direction,
                       goal=goal, sampled=baseline, effective=effective, frame=frame_at(session, i))
            if session[CONTACT] in (2, 3):
                row["editedX"], = struct.unpack_from("<f", session, APPLIED + 4 * i)
            if session[CONTACT] in (2, 4, 7):
                revision, = struct.unpack_from("<I", session, REVISIONS + i*4)
                if revision:
                    row["revision"] = revision
                form, graph, point, key, heading, x = ACTOR_EDIT.unpack_from(session, EDITS + i*ACTOR_EDIT.size)
                if graph:
                    row["actorEdit"] = dict(form=f"{form:08X}", graph=graph, point=point, state=key,
                                            heading=heading, x=x)
            if gate == 2:
                require(session[CONTACT] in (4, 6, 7), "Unexpected graph-only sample")
                for key in ("state", "direction", "goal", "sampled", "effective", "enabled"):
                    del row[key]
            yield row


def publish(session, form, state, project, previous, heading, points, index, new_x, *, stage_only=False):
    require(len(points) <= 32 and 0 < index < len(points) - 1, "Unsupported curve")
    require(struct.unpack_from("<I", session, 4)[0] == 0, "Edit already published")
    struct.pack_into("<Ii32sffIIf", session, 20, form, state, project.encode(), previous, heading,
                     len(points), index, new_x)
    for i, point in enumerate(points):
        struct.pack_into("<ff", session, 80 + 8*i, point["X"], point["Y"])
    if not stage_only:
        struct.pack_into("<I", session, 4, 1)


def experiment(va, command, pointer, session, curves, target, cold):
    bp = re.search(r"Breakpoint (\d+) at ", command(f"break *{va[63306] + 0x75:#x}"))
    require(bp, "Cannot observe the modifier result")
    require(not command(f"condition {bp[1]} (*(int*)($rbx+0x58) & 0x7fffffff) != 0").strip(),
            "Cannot filter nonzero goals")
    points = curves[0]["Points"]
    require(curves[0]["Direction"] == 0 and 5 <= len(points) <= 32 and points[3]["X"] == 76,
            "Expected stock DefaultFemale state 0 forward curve")
    previous = struct.unpack("<f", struct.pack("<f", curves[-1]["Direction"]))[0]
    phase = 0
    cold_actors = set()
    changed = peer = False
    seen = set()
    for stop in range(250):
        result = command("cont", 90)
        if f"Stopped on breakpoint {bp[1]} at " not in result:
            command("bt")
            raise RuntimeError(result[-600:])
        if stop == 0:
            command("bt")
            require("havokliveeditor" in command("info share").lower(), "Plugin not loaded; check skse64.log")
        context = int(command("print $rdi").strip(), 16)
        wrapper = pointer(pointer(pointer(context) + 0x58) + 0x30)
        require(pointer(wrapper) == va[232870], "Unexpected graph wrapper")
        actor = pointer(wrapper + 0x210)
        form = int(command(f"print *(unsigned int*)({actor:#x}+0x14)").strip(), 0)
        modifier = int(command("print $rbx").strip(), 16)
        state, direction = struct.unpack("<if", pointer(modifier + 0x50).to_bytes(8, "little"))
        goal, stored = struct.unpack("<ff", pointer(modifier + 0x58).to_bytes(8, "little"))
        row = next((r for r in samples(session, newest=True) if
                    (r["form"], r["state"], r["direction"], r["goal"], r["effective"]) ==
                    (f"{form:08X}", state, direction, goal, stored)), None)
        require(row, f"No published sample for {form:08X} at {goal} -> {stored}")
        # WineDbg can report the same worker stop twice without a new query.
        if row["seq"] in seen:
            continue
        seen.add(row["seq"])
        if row["phase"] != phase or row["project"] != PROJECT or state != 0 or not row["enabled"]:
            continue
        eligible = (direction == 0 or previous < direction < 1) and points[2]["Y"] < goal < points[4]["Y"]
        if cold:
            if eligible and form not in cold_actors:
                print("Fresh session", row, flush=True)
                cold_actors.add(form)
                if len(cold_actors) >= 2:
                    return
            continue
        if phase == 0 and eligible and form != 0x14 and target in (None, form):
            target = form
            publish(session, form, state, PROJECT, previous, 0, points, 3, 70)
            print("Baseline", row, flush=True)
            phase = 1
        elif phase == 1:
            if form == target and stored != row["sampled"]:
                require(eligible, "Out-of-scope change")
                if not changed:
                    print("Preview", row, flush=True)
                changed = True
            if form != target and eligible:
                require(stored == row["sampled"], "Bystander changed")
                if not peer:
                    print("Same-curve control", row, flush=True)
                peer = True
            if changed and peer:
                phase = 2
                struct.pack_into("<I", session, 4, phase)
        elif phase == 2 and form == target and eligible:
            require(stored == row["sampled"], "Undo failed")
            print("Undo", row, flush=True)
            return
    raise RuntimeError(f"No full A/B/undo in 250 stops: phase={phase}, changed={changed}, peer={peer}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--actor", type=lambda s: int(s, 16), help="stock NPC reference FormID, hex")
    mode.add_argument("--cold", action="store_true", help="load the exported curve for all actors without a preview")
    args = parser.parse_args()
    addresses = check_ledger()
    replay = ["dotnet", str(REPLAY), str(EXE.parent / "Data")]
    curves = json.loads(subprocess.check_output([*replay, "--curves", PROJECT, "0"]))
    trace = OUT / ("cold.jsonl" if args.cold else "preview.jsonl")
    with sandbox() as session, test_cell(loose=args.cold):
        if args.cold:
            meshes = GAME / "Data/meshes"
            meshes.mkdir()
            subprocess.run([*replay, "--export", str(meshes)], check=True)
        try:
            observe(addresses, lambda *params: experiment(*params, session, curves, args.actor, args.cold),
                    log_name="cold.log" if args.cold else "plugin.log")
            target, = struct.unpack_from("<I", session, 20)
        finally:
            if session[16] == 1:
                with trace.open("w") as stream:
                    for row in samples(session):
                        stream.write(json.dumps(row) + "\n")
    check = ["--cold"] if args.cold else ["--preview", f"{target:08X}"]
    subprocess.run([*replay, *check, str(trace)], check=True)
