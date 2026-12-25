"""Reversible player walk experiment, stock 1.7.104 in the disposable Wine sandbox."""
import argparse
import json
import math
import re
import statistics
import struct
import subprocess

from animdata import replay
from preview import MOTION, OUT, REPLAY, publish, samples, sandbox
from speed import test_cell
from verify import EXE, check_ledger, observe, require


PROJECT = "DefaultMale"
CLIPS = ("MT_WalkForwardSlow", "MT_WalkForward")
FEET = ("NPC L Foot [Lft ]", "NPC R Foot [Rft ]")
INPUT = 0.74


def trace(va, command, pointer, session, curves, trial):
    def reg(name):
        return int(command(f"print ${name}").strip(), 16)

    def read(address, fmt):
        count = struct.calcsize("<" + fmt) // 4
        response = command(f"x/{count}x {address:#x}")
        words = [int(x, 16) for line in response.splitlines()
                 for x in re.findall(r"\b[0-9a-f]{8}\b", line.rpartition(":")[2])]
        require(len(words) == count, f"Bad read at {address:#x}")
        return struct.unpack("<" + fmt, struct.pack(f"<{count}I", *words))

    def string(address):
        return command(f"x/s {address:#x}").strip() if address else None

    def stop(address):
        bp = re.search(r"Breakpoint (\d+) at ", command(f"break *{address:#x}"))
        require(bp, f"Cannot break at {address:#x}")
        return int(bp[1])

    def condition(bp, expr):
        require(not command(f"condition {bp} {expr}").strip(), "Cannot filter stop")

    def write(address, bits):
        require(not command(f"set *(int*){address:#x} = {bits:#x}").strip(), "Cannot set test input")

    def find_feet(wrapper):
        data, capacity, _, count, _ = read(wrapper + 0x160, "Q4I")
        require(data and 0 < count <= capacity <= 1024, "Bad skeleton array")
        indices = {}
        for i in range(count):
            node = pointer(data + 16*i)
            if not node or pointer(node) != va[237098]:
                continue
            name = string(pointer(node + 0x10))
            if name in FEET:
                indices[name] = i
        require(len(indices) == 2, "Missing third-person feet")
        return [indices[name] for name in FEET]

    # Select the actual player graph before touching the controls. Avoid nested
    # WineDbg conditions: startup graphs can have a null holder.
    select = stop(va[37943])
    condition(select, "*(int*)($rcx+0x14) == 0x14")
    graph = stop(va[63587] + 0x4e5)
    start = stop(va[41996] + 0x11a)
    finish = stop(va[41996] + 0x8cb)
    wrapper = player = pending = None
    phase = 0
    elapsed = 0
    last_seq = -1
    points = curves[0]["Points"]
    require(curves[0]["Direction"] == 0 and points[3]["X"] == 76, "Unexpected player curve")
    for _ in range(1100):
        response = command("cont", 70)
        hit = re.search(r"Stopped on breakpoint (\d+) at ", response)
        require(hit, response[-500:])
        bp = int(hit[1])
        if not player:
            player = pointer(va[403521])
            require(pointer(player) == va[208040], "Player singleton unavailable")
            condition(graph, f"*(unsigned int*)($rdi+0x210) == {player & 0xffffffff:#x}")
        if bp == select:
            require(reg("rcx") == player, "Unexpected MOVT receiver")
            record = reg("rdx")
            require(pointer(record) == va[195269] and pointer(player + 0x1f8) != 0, "Invalid MOVT")
            race = pointer(player + 0x1f8)
            require(pointer(race) == va[195941], "Unexpected race type")
            entries = pointer(race + 0x448)
            count, = read(race + 0x458, "I")
            require(count <= 512 and (entries or not count), "Invalid race overrides")
            override = next((entries + i*56 for i in range(count) if pointer(entries + i*56) == record), None)
            trial["selection"] = dict(form=f"{read(record+0x14, 'I')[0]:08X}", name=string(pointer(record+32)),
                                      speeds=read(record+40, "8f"), race=f"{read(race+0x14, 'I')[0]:08X}",
                                      override=read(override+8, "8f") if override else None)
            command("bt")
            print("Selected", trial["selection"], flush=True)
            condition(select, 0)
        elif bp == graph:
            candidate = reg("rdi")
            if pointer(candidate+0x210) != player or string(pointer(candidate+0x1f0)) != PROJECT:
                continue
            require(pointer(candidate) == va[232870], "Unknown graph wrapper")
            wrapper = candidate
            feet = find_feet(wrapper)
            trial["bones"] = feet
            condition(graph, 0)
            struct.pack_into("<I", session, MOTION, 1)
        elif bp == finish:
            if pending is None:
                continue
            require(reg("rsp") == stack, "Mismatched movement stack")
            pending["angle"], pending["request"] = read(pointer(reg("rsi")+8)+8, "2f")
            trial["inputs"].append(pending)
            pending = None
        elif bp == start:
            if not wrapper or session[MOTION+4] != 1:
                continue
            camera = pointer(va[400802])
            require(pointer(camera+0x28) == pointer(camera+0x100), "Lost third person")
            pc, agent, stack = reg("rax"), reg("r14"), reg("rsp")
            require(pc == pointer(va[400864]) and pointer(pc) == va[208694] and
                    pointer(agent) == va[208383] and pointer(agent-8) == player+0xc0 and
                    pointer(player+0xc0) == va[208052], "Unknown controls or provider")
            high = pointer(pointer(player+0xf8)+16)
            speeds = read(high+0xf8, "8f")
            require(speeds == read(reg("rbp")-64, "8f"), "Stale speed provider")
            require(pointer(wrapper) == va[232870] and pointer(wrapper+0x210) == player, "Player graph changed")
            data = pointer(wrapper+0x160)
            pos = []
            for name, i in zip(FEET, feet):
                node = pointer(data + i*16)
                require(pointer(node) == va[237098] and string(pointer(node+16)) == name, "Foot changed")
                pos.append(read(node+0xa0, "3f"))
            row = next((r for r in samples(session, newest=True) if r["player"] and
                        r["project"] == PROJECT and r["frame"]), None)
            if not trial["inputs"]:
                command("bt")
                trial["process"] = dict(name=string(pointer(high+0xf0)), speeds=speeds,
                                        response=read(pc+0xa4, "I8f"))
            if row and row["seq"] != last_seq and row["phase"] == phase:
                last_seq = row["seq"]
                if row["goal"] > 30 and "clips" in row["frame"]:
                    elapsed += row["frame"]["dt"]
                if elapsed >= 4.2:
                    print("Phase", phase, "elapsed", round(elapsed, 3), "goal", row["goal"],
                          "position", row["frame"]["position"], flush=True)
                    if phase == 2:
                        require("selection" in trial, "Did not observe MOVT selection")
                        return
                    if phase == 0:
                        publish(session, 0x14, 0, PROJECT, curves[-1]["Direction"], 0, points, 3, 70)
                    else:
                        struct.pack_into("<I", session, 4, 2)
                    phase += 1
                    elapsed = 0
            # Only the disposable debuggee receives input; no desktop keystrokes.
            require(pending is None, "Missing controller output")
            write(pc+0x24, 0)
            write(pc+0x28, struct.unpack("<I", struct.pack("<f", INPUT))[0])
            write(pc+0x48, read(pc+0x48, "I")[0] & 0xffff00ff)
            pending = dict(seq=row["seq"] if row else None, feet=pos, walk=speeds[4], run=speeds[5],
                           current=read(high+0x88, "3f"), desired=read(high+0xb8, "3f"))
        else:
            raise RuntimeError(response[-500:])
    raise RuntimeError(f"Trial incomplete in phase {phase}, {elapsed}s")


def capture():
    trial = dict(input=INPUT, inputs=[])
    curves = replay("--curves", PROJECT, "0")
    with sandbox() as session, test_cell(cell="QASmoke"):
        try:
            observe(check_ledger(), lambda *args: trace(*args, session, curves, trial), log_name="walk.log")
        finally:
            (OUT / "walk-input.json").write_text(json.dumps(trial, allow_nan=False))
            if session[16] == 1:
                with (OUT / "walk.jsonl").open("w") as stream:
                    for row in samples(session):
                        stream.write(json.dumps(row, allow_nan=False) + "\n")


def summarize(series, duration, distance):
    # Take the last 3.1 sim seconds, leaving at least two updates for propagation.
    elapsed = 0
    start = len(series) - 1
    while elapsed < 3.1 and start > 0:
        elapsed += series[start][0]["frame"]["dt"]
        start -= 1
    require(start >= 2 and elapsed >= 3.1, "Short steady walk")
    series = series[start:]
    first = series[0][0]
    samples_at_height = {h: [] for h in (7.5, 8.0, 8.5)}
    times, travel = [0, 0], 0
    for (old, a), (row, b) in zip(series, series[1:]):
        prior, frame = old["frame"], row["frame"]
        dt = frame["dt"]
        require(0 < dt < duration / 2 and frame["step"] == prior["step"] + 1 and
                frame["graph"] == prior["graph"] != 0, "Graph gap or ambiguous clip wrap")
        require(row["effective"] == old["effective"] == frame["before"] == frame["parameter"] and
                frame["after"] == row["effective"] and frame["weight"] == frame["output"]["weight"],
                "Unsettled graph or blend")
        require(frame["weight"] == first["frame"]["weight"] and
                [c["binding"] for c in prior["clips"]] == [c["binding"] for c in frame["clips"]],
                "Blend or binding changed")
        for i in range(2):
            # One possible forward wrap; the file duration is rounded to decimal seconds.
            advance = (frame["clips"][i]["time"] - prior["clips"][i]["time"]) % duration
            require(0 < advance < duration / 2, "Clip restarted or stopped")
            times[i] += advance
        travel += math.dist(prior["position"], frame["position"])
        for left, right in zip(a["feet"], b["feet"]):
            height = max(left[2] - prior["position"][2], right[2] - frame["position"][2])
            for h, speeds in samples_at_height.items():
                if height <= h:
                    speeds.append(math.dist(left[:2], right[:2]) / dt)
    require(abs(times[0]-times[1]) < 0.001, "Walk clips lost synchronization")
    require(all(len(speeds) >= 4 for speeds in samples_at_height.values()), "Insufficient low-foot samples")
    rate = times[1] / elapsed
    return dict(phase=first["phase"], first=first["seq"], last=series[-1][0]["seq"], dt=elapsed,
                intervals=len(series)-1, blendInput=first["effective"], walkWeight=first["frame"]["weight"],
                clipRate=rate, animdataSpeed=rate * distance / duration, worldSpeed=travel / elapsed,
                lowFoot={str(h): dict(count=len(s), median=statistics.median(s)) for h, s in samples_at_height.items()})


def analyze(trial, rows):
    process, selection = trial["process"], trial["selection"]
    require(selection["form"] == "0003580D" and selection["name"] == process["name"] == "NPCDefault",
            "Not the stock player movement state")
    report = analyze_motion(trial["inputs"], rows, process["speeds"][4])
    return dict(movt=selection, process=process, input=trial.get("input", INPUT), **report)


def analyze_motion(inputs, rows, walk_limit):
    require(all(r["seq"] == i for i, r in enumerate(rows)), "Lost samples")
    controls = [r for r in rows if r["player"] and r["project"] == "FirstPerson" and
                r["phase"] == 1 and r["goal"] > 0]
    require(controls and all(r["effective"] == r["sampled"] for r in controls), "First-person control failed")
    clips = replay("--motion", PROJECT, *CLIPS)
    slow, walk = (clips[name] for name in CLIPS)
    movement = walk["movement"]
    require(movement and slow["CacheIndex"] == walk["CacheIndex"] and len(movement["translations"]) == 1
            and all(c["CropStartTime"] == c["CropEndTime"] == 0 for c in clips.values()), "Unexpected walk cache")
    by_phase = [[], [], []]
    for sample in inputs:
        if sample["seq"] is None:
            continue
        r = rows[sample["seq"]]
        frame = r["frame"]
        require(r["player"] and r["project"] == PROJECT and frame, "Unpaired input")
        if not frame.get("output") or not sample["request"]:
            continue
        require(tuple(c["name"] for c in frame["clips"]) == CLIPS, "Wrong walk ladder")
        require(r["direction"] == sample["angle"] == 0 and r["state"] == 0 and r["enabled"],
                "Walk direction or state changed")
        by_phase[r["phase"]].append((r, sample))
    require(all(by_phase), "Missing phase")
    goal = by_phase[0][-1][0]["goal"]
    request = by_phase[0][-1][1]["request"]
    for series in by_phase:
        require(all(abs(r["goal"] - goal) < 0.001 and abs(s["request"] - request) < 0.001
                    and s["walk"] == walk_limit for r, s in series), "Controller changed")
    baseline, edit, undo = [summarize(series, movement["Duration"], movement["Travel"]) for series in by_phase]
    require(baseline["blendInput"] == undo["blendInput"] > edit["blendInput"] and
            baseline["walkWeight"] == undo["walkWeight"] > edit["walkWeight"], "Blend A/B/undo failed")
    require(abs(undo["clipRate"] - baseline["clipRate"]) < 0.01 and
            baseline["clipRate"] - edit["clipRate"] > 0.05, "Clip A/B/undo failed")
    phases = [baseline, edit, undo]
    require(all(abs(s["worldSpeed"] - request) < 0.25 for s in phases), "Walk obstructed or unmatched")
    return dict(request=request, goal=goal, firstPersonControls=len(controls),
                cacheIndex=walk["CacheIndex"], phases=phases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    if not parser.parse_args().offline:
        capture()
    subprocess.run(["dotnet", str(REPLAY), str(EXE.parent / "Data"), "--preview", "14",
                    str(OUT / "walk.jsonl")], check=True)
    report = analyze(json.loads((OUT / "walk-input.json").read_text()),
                     [json.loads(line) for line in (OUT / "walk.jsonl").read_text().splitlines()])
    (OUT / "walk-report.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    for phase in report["phases"]:
        print(phase)
