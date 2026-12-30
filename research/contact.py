"""Free-running QASmoke walk. Only the camera transition stops WineDbg after startup."""
import argparse
import hashlib
import json
import math
import re
import statistics
import struct
import subprocess

from animdata import replay
from preview import SUPPORT, SUPPORTS
from preview import (CONTACT, EVENT, EVENTS, GAME, OUT, POSE, REPLAY, TRIAL, publish, samples, sandbox)
from speed import test_cell
from verify import EXE, check_ledger, observe, require
from walk import CLIPS, PROJECT, analyze_motion


def reference_clips(plan):
    """Whole-clip horizontal path speed at the authored clock, including the origin."""
    for project in plan["projects"]:
        if project["output"]:
            continue
        for motion in project["motions"]:
            xy = [(0, 0), *(key[1:3] for key in motion["xyz"])]
            speed = sum(math.dist(a, b) for a, b in zip(xy, xy[1:])) / motion["duration"]
            for name in motion["names"]:
                yield project["name"], name, speed


def stage_curves(source=None):
    path = OUT / "projects.json"
    plan = json.loads(path.read_bytes()) if path.exists() else replay("--projects")
    projects = {p["name"]: p for p in plan["projects"]}
    args = ("--cache", str(source)) if source else ()
    raw = subprocess.check_output(["dotnet", str(REPLAY), str(EXE.parent / "Data"), *args, "--actor-curves"])
    records = [(project, state["Key"], record) for project, states in json.loads(raw).items()
               for state in states for record in state["Records"]]
    manifest = OUT/"stance.json"
    if manifest.is_file():
        report = json.loads(manifest.read_bytes())
        with (GAME/"hle-phases.bin").open("xb") as phases:
            for project, info in report["projects"].items():
                for clip in info["clips"]:
                    if not clip["stable"]:
                        continue
                    bits = bytes(sum(1 << i for i, steps in enumerate(clip["phases"])
                                     if any(((j+.5)/128-w["start"]) % 1 < w["length"] for w in steps))
                                 for j in range(128))
                    phases.write(struct.pack("<32sIIf128s", project.encode(), clip["binding"],
                                             len(clip["phases"]), clip["duration"], bits))
        if report.get("curves") == hashlib.sha256(raw).hexdigest():
            with (GAME/"hle-stance.bin").open("xb") as hints:
                for project, info in report["projects"].items():
                    for p in info["proposals"]:
                        hints.write(struct.pack("<32sII5f48s", project.encode(), p["state"], p["point"],
                                                p["y"], p["oldX"], p["x"], p["predictedBefore"],
                                                p["predictedAfter"], p["clip"].encode()))
    with (GAME / "hle-curves.bin").open("xb") as target:
        target.write(struct.pack("<I", len(records)))
        for project, key, record in records:
            p = projects.get(project)
            axis = "unknown" if not p else p["axis"] if p["ladders"] else "unresolved" if p["output"] else ""
            require(len(project) < 32 and len(axis) < 32, project)
            points = record["Points"]
            target.write(struct.pack("<32s32sIfI", project.encode("ascii"), axis.encode("ascii"),
                                     key, record["Direction"], len(points)))
            for point in points:
                target.write(struct.pack("<ff", point["X"], point["Y"]))
        clips = sorted(reference_clips(plan))
        target.write(struct.pack("<I", len(clips)))
        for project, name, speed in clips:
            require(len(project) < 32 and 0 < len(name) < 48 and math.isfinite(speed), name)
            target.write(struct.pack("<32s48sf", project.encode("ascii"), name.encode("ascii"), speed))
    return plan


def prepare(session, value, mode):
    base = replay("--movt")["03580D:Skyrim.esm"]
    curves = replay("--curves", PROJECT, "0")
    points = curves[0]["Points"]
    clips = replay("--motion", PROJECT, *CLIPS)
    walk = clips[CLIPS[1]]
    movement = walk["movement"]
    require(base["Name"] == "NPCDefault" and curves[0]["Direction"] == 0 and points[3]["X"] == 76 and
            clips[CLIPS[0]]["CacheIndex"] == walk["CacheIndex"], "Unexpected game data")
    publish(session, 0x14, 0, PROJECT, curves[-1]["Direction"], 0, points, 3, 70, stage_only=True)
    TRIAL.pack_into(session, CONTACT, mode, 0, 0, 0, value, base["ForwardWalk"],
                    base["ForwardRun"], movement["Duration"], movement["Travel"], walk["CacheIndex"])


def run(va, command, pointer, session, manual):
    bp = re.search(r"Breakpoint (\d+) at ", command(f"break *{va[50790]:#x}"))
    require(bp, "Cannot observe the end-of-trial camera switch")
    for _ in range(6):
        response = command("cont", 180 if manual else 100)
        if f"Stopped on breakpoint {bp[1]} at " not in response:
            command("bt")
            raise RuntimeError(response[-500:])
        if session[CONTACT + 4]:
            require(int(command("print $rcx").strip(), 16) == pointer(va[400802]), "Wrong camera")
            command("bt")
            return
    raise RuntimeError("Missed end of walk")


def decode(session):
    mode, done, count, draws, value, base, run, duration, distance, key = TRIAL.unpack_from(session, CONTACT)
    require(count <= 512, "Animation event overflow")
    tags = []
    for i in range(count):
        ready, slot, tag = EVENT.unpack_from(session, EVENTS + i * EVENT.size)
        require(ready, "Incomplete animation event")
        tags.append(dict(seq=slot, tag=tag.partition(b"\0")[0].decode("ascii")))
    poses = []
    rows = list(samples(session))
    for row in rows:
        seq = row["seq"]
        ready, flags, *f = POSE.unpack_from(session, CONTACT + TRIAL.size + seq * POSE.size)
        if ready:
            if mode == 7 and key in (2435,2436):
                direct, projected, *xyz = SUPPORT.unpack_from(session, SUPPORTS + seq*SUPPORT.size)
                poses.append(dict(seq=seq, direct=direct, projected=projected,
                                  supports=[xyz[i:i+3] for i in range(0, 24, 3)]))
                continue
            if mode == 7 and key == 2434:
                poses.append(dict(seq=seq, flags=flags, hooves=[f[i:i+3] for i in range(0, 12, 3)]))
                continue
            poses.append(dict(seq=seq, flags=flags, feet=[f[:3], f[3:6]], ground=[f[6:9], f[9:12]],
                              angle=f[12], request=f[13], walk=f[14], run=f[15]))
    print(f"Status {done}: {len(rows)} samples, {len(poses)} poses, {count} events, {draws} UI draws")
    return rows, dict(mode=mode, done=done, input=value, baseWalk=base, baseRun=run, duration=duration,
                      distance=distance, key=key, draws=draws, tags=tags, poses=poses)


def capture(name, value, mode=1, screenshot=None, *, movt=False):
    with sandbox() as session, test_cell(cell="QASmoke"):
        prepare(session, value, mode)
        if mode in (2, 3):
            stage_curves()
        if movt:
            (GAME / "hle-movt-smoke.request").touch()
        if screenshot:
            require(not screenshot.exists(), "Screenshot already exists")
            (GAME / "hle-shot.request").touch(exist_ok=False)
        try:
            observe(check_ledger(), lambda *args: run(*args, session, mode == 2), log_name=name + ".log")
        finally:
            if session[16] == 1:
                rows, data = decode(session)
                (OUT / (name + ".json")).write_text(json.dumps(data, allow_nan=False))
                (OUT / (name + ".jsonl")).write_text("".join(json.dumps(r, allow_nan=False) + "\n" for r in rows))
            else:
                print("Plugin status:", session[16])
        if screenshot:
            from PIL import Image
            with Image.open(GAME / "hle-frame.dds") as image, screenshot.open("xb") as dest:
                image.convert("RGB").save(dest, format="PNG")
                print("Archived", image.size, screenshot)


def analyze(data, rows):
    require(data["mode"] == data["done"] == 1, "Expected completed automated walk")
    poses = data["poses"]
    require(poses and all(p["flags"] & 3 == 3 for p in poses), "Missing foot bones")
    limit = poses[-1]["walk"]
    require(limit > 0, "No NPCDefault speed limit")
    report = analyze_motion(poses, rows, limit)
    require(abs(report["request"] / limit - report["goal"] / data["baseWalk"]) < 1e-4,
            "Controller/graph scale changed")
    report.update(input=data["input"], walkLimit=limit, draws=data["draws"], poseCount=len(poses),
                  ikFrames=sum(bool(p["flags"] & 4) for p in poses),
                  bothHit=sum(p["flags"] & 24 == 24 for p in poses),
                  eitherPlanted=sum(bool(p["flags"] & 96) for p in poses))
    indices = {p["seq"]: i for i, p in enumerate(poses)}
    for prior, pose in zip(poses, poses[1:]):
        a, b = (rows[x["seq"]]["frame"] for x in (prior, pose))
        require(a["graph"] == b["graph"] and a["step"] + 1 == b["step"], "Nonconsecutive poses")
    tags = ("FootLeft", "FootRight")
    last = None
    for phase in report["phases"]:
        phase["events"] = []
        phase["hz"] = phase["intervals"] / phase["dt"]
        require(phase["hz"] > 30, "Low-frequency trace")
    for event in data["tags"]:
        if event["tag"] not in tags:
            continue
        seq = event["seq"]
        side = tags.index(event["tag"])
        require(side != last and seq in indices, "Unpaired or repeated footfall")
        last = side
        row = rows[seq]
        time = row["frame"]["clips"][1]["time"]
        height = poses[indices[seq]]["feet"][side][2] - row["frame"]["position"][2]
        require(0 < height < 8, "Event foot not near floor")
        # A fixed interval after the event avoids the landing transient. Reject
        # incomplete windows and never pool velocities across an edit boundary.
        elapsed, speeds, heights = 0, [], []
        for i in range(indices[seq] + 1, len(poses)):
            pose = poses[i]
            r = rows[pose["seq"]]
            if r["phase"] != row["phase"]:
                break
            dt = r["frame"]["dt"]
            require(0 < dt < 0.1, "Long pose interval")
            if elapsed >= 0.15 and elapsed + dt <= 0.45:
                foot = pose["feet"][side]
                speeds.append(math.dist(foot[:2], poses[i-1]["feet"][side][:2]) / dt)
                heights.append(foot[2] - r["frame"]["position"][2])
            elapsed += dt
            if elapsed >= 0.45:
                break
        window = dict(**event, localTime=time, height=height)
        if elapsed >= 0.45:
            require(len(speeds) >= 6 and max(heights) < 8, "Unreliable stance window")
            window.update(median=statistics.median(speeds), count=len(speeds))
        report["phases"][row["phase"]]["events"].append(window)
    for phase in report["phases"]:
        complete = [e for e in phase["events"] if "median" in e]
        require({e["tag"] for e in complete} == set(tags), "Missing complete left/right windows")
        phase["stanceDrift"] = statistics.median(e["median"] for e in complete)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--input", type=float, choices=(0.71, 0.74), default=0.74)
    args = parser.parse_args()
    name = f"contact-{round(args.input*100)}"
    if not args.offline:
        capture(name, args.input)
    data = json.loads((OUT / (name + ".json")).read_text())
    require(data["done"] == 1, "Trial failed or incomplete")
    subprocess.run(["dotnet", str(REPLAY), str(EXE.parent / "Data"), "--preview", "14",
                    str(OUT / (name + ".jsonl"))], check=True)
    rows = [json.loads(line) for line in (OUT / (name + ".jsonl")).read_text().splitlines()]
    report = analyze(data, rows)
    (OUT / (name + "-report.json")).write_text(json.dumps(report, indent=2, allow_nan=False))
    for phase in report["phases"]:
        print({k: round(phase[k], 4) for k in ("phase", "hz", "clipRate", "worldSpeed", "stanceDrift")})
