"""Observe animation-driven translation and resolve the graph's MOVT names in the stock cell."""
import argparse
import json
import math
import re
import struct
import subprocess

from preview import OUT, PROJECT, REPLAY, sandbox
from speed import test_cell
from verify import EXE, check_ledger, observe, require


def replay(*args):
    return json.loads(subprocess.check_output(["dotnet", str(REPLAY), str(EXE.parent / "Data"), *args]))


def trace(va, command, pointer, result):
    def reg(name):
        return int(command(f"print ${name}").strip(), 16)

    def read(address, fmt):
        fmt = "<" + fmt
        count = struct.calcsize(fmt) // 4
        text = command(f"x/{count}x {address:#x}")
        words = [int(x, 16) for line in text.splitlines()
                 for x in re.findall(r"\b[0-9a-f]{8}\b", line.rpartition(":")[2])]
        require(len(words) == count, f"Short read at {address:#x}")
        return struct.unpack(fmt, struct.pack(f"<{count}I", *words))

    def string(address):
        value = command(f"x/s {address:#x}").strip()
        require(value and len(value) < 128, f"Unexpected string at {address:#x}")
        return value

    def stop(address, condition):
        bp = re.search(r"Breakpoint (\d+) at ", command(f"break *{address:#x}"))
        require(bp and not command(f"condition {bp[1]} {condition}").strip(), "Cannot set condition")
        return int(bp[1])

    def movement_types(wanted):
        # TESDataHandler::formArrays[FormType::MovementType] on the pinned build.
        array = pointer(va[400269]) + 0x10 + 0x7f * 0x18
        data, capacity, _, count, _ = read(array, "Q4I")
        require(data and 0 < count <= capacity <= 4096, "Unexpected MOVT array")
        speeds = ("LeftWalk", "LeftRun", "RightWalk", "RightRun", "ForwardWalk", "ForwardRun", "BackWalk", "BackRun")
        records = {}
        for i in range(count):
            form = pointer(data + 8*i)
            require(form and pointer(form) == va[195269], "Unexpected movement type vtable")
            name_ptr = pointer(form + 0x20)
            if not name_ptr:
                continue
            name = string(name_ptr)
            if name.casefold() in wanted:
                form_id, = read(form + 0x14, "I")
                records[f"{form_id:08X}"] = dict(Name=name, **dict(zip(speeds, read(form + 0x28, "8f"))))
        return records

    # Collect both independent paths. A nonzero goal alone doesn't identify the active clip.
    speed = stop(va[63306] + 0x75, "(*(int*)($rbx+0x58) > 0x41e00000)")
    delta = stop(va[32703] + 0x2af, "(*(int*)($rsp+0x34) & 0x7fffffff) != 0")
    for _ in range(120):
        response = command("cont", 60)
        hit = re.search(r"Stopped on breakpoint (\d+) at ", response)
        require(hit and int(hit[1]) in (speed, delta), response[-400:])
        if int(hit[1]) == speed:
            graph = pointer(pointer(reg("rdi")) + 0x58)
            wrapper = pointer(graph + 0x30)
            require(pointer(graph) == va[220287] and pointer(wrapper) == va[232870], "Unknown graph")
            if string(pointer(wrapper + 0x1f0)) != PROJECT:
                continue
            data = pointer(graph + 0x88)
            names = pointer(data + 0x78)
            initial = pointer(data + 0x70)
            count, = read(names + 0x38, "I")
            require(0 < count <= 4096 and read(initial + 0x18, "I") == (count,), "Invalid variable table")
            constants = {}
            strings = pointer(names + 0x30)
            for i in range(count):
                address = pointer(strings + i * 8) & ~1
                if address and pointer(address).to_bytes(8, "little").startswith(b"iState_"):
                    constants[string(address)[7:]] = read(pointer(initial + 0x10) + 4*i, "i")[0]
            state, direction, goal, sampled = read(reg("rbx") + 0x50, "ifff")
            if state != 0:
                continue
            result["liveMovt"] = movement_types({n.casefold() for n, value in constants.items() if value == state})
            result["speed"] = dict(project=PROJECT, form=f"{read(pointer(wrapper+0x210)+0x14, 'I')[0]:08X}",
                                   state=state, direction=direction, goal=goal, sampled=sampled, constants=constants)
            command(f"condition {speed} 0")
        else:
            sp, bp, clip, actor = (reg(name) for name in ("rsp", "rbp", "rbx", "r13"))
            require(pointer(bp + 0xb8) == va[42246] + 0x104, "Not the animation-driven agent")
            require(pointer(actor) in (va[207886], va[208040]), "Unknown actor")
            # Saved caller R15 points to the step arguments. Read both sample vectors before subtraction.
            dt, = read(pointer(bp + 0x90) + 0x1c, "f")
            rate, _, weight, time = read(clip - 12, "4f")
            previous, current = read(sp + 0x60, "3f"), read(sp + 0x30, "3f")
            project = string(pointer(bp + 0xe0))
            name = string(pointer(clip - 0x14))
            if project != PROJECT or name not in ("Chair_FrontExit", "Chair_RightExit", "Chair_LeftExit"):
                continue
            if math.dist(previous, current) < 0.01 or min(time, dt, weight) <= 0:
                continue
            movement = pointer(bp - 0x68)
            keys = pointer(movement)
            require(keys & 1 and read(movement + 8, "I") == (1,), "Expected single key with implicit origin")
            key = keys & ~1
            duration, = struct.unpack("<e", read(key + 12, "4s")[0][:2])
            command("bt")
            result["delta"] = dict(form=f"{read(actor+0x14, 'I')[0]:08X}", project=project, clip=name,
                                   denseIndex=pointer(pointer(bp - 0x70) + 4) & 0xffff, time=time,
                                   runtimeDuration=duration, runtimeEnd=read(key, "3f"),
                                   rate=rate, dt=dt, weight=weight, previous=previous, current=current)
            command(f"condition {delta} 0")
        if "speed" in result and "delta" in result:
            return
    raise RuntimeError(f"Missing stock chair or sampler observation: {result}")


def check(result):
    speed, delta = result["speed"], result["delta"]
    names = {name.casefold() for name, value in speed["constants"].items() if value == speed["state"]}
    result["movt"] = {key: record for key, record in replay("--movt").items()
                      if (record["Name"] or "").casefold() in names}
    require(result["movt"], f"No MOVT for {names}")
    stock = result["movt"].get("03580D:Skyrim.esm")
    live = result["liveMovt"].get("0003580D")
    require(stock and live and all(stock[k] == v if k == "Name" else math.isclose(stock[k], v, abs_tol=0.0001)
                                   for k, v in live.items()), "NPCDefault MOVT differs from masters")
    entry = replay("--motion", delta["project"], delta["clip"])[delta["clip"]]
    movement = entry["movement"]
    require(movement and len(movement["translations"]) == 1, "Expected stock single-key exit")
    duration, *end = movement["translations"][0]
    delta.update(cacheIndex=entry["CacheIndex"], duration=duration, end=end)
    require(duration > 0 and 0 < delta["dt"] < 1 and 0 < delta["weight"] <= 1, "Invalid step")
    require(math.dist(delta["runtimeEnd"], end) < 0.001 and
            delta["runtimeDuration"] == struct.unpack("<e", struct.pack("<e", duration))[0],
            "Runtime key differs from cache")
    errors = []
    for key, t in (("current", delta["time"]), ("previous", delta["time"] - delta["dt"] * delta["rate"])):
        expected = [x * max(0, min(1, t / delta["runtimeDuration"])) for x in end]
        errors.append(math.dist(expected, delta[key]))
    delta["maxError"] = max(errors)
    delta["weightedTravel"] = math.dist(delta["previous"], delta["current"]) * delta["weight"]
    delta["keySpeed"] = math.hypot(*delta["runtimeEnd"]) / delta["runtimeDuration"]
    require(delta["maxError"] < 0.001, f"Translation mismatch: {delta}")


def compare(result):
    """Project the two synchronized walk clips onto their shared animdata curve, not the capsule."""
    from motion import measure

    rows = [json.loads(line) for line in (OUT / "motion.jsonl").read_text().splitlines()]
    require(all(i == r["seq"] for i, r in enumerate(rows)), "Noncontiguous trace")
    targets = {r["form"] for r in rows if r["sampled"] != r["effective"]}
    require(len(targets) == 1, "Expected a single actor preview")
    target, = targets
    names = ("MT_WalkForwardSlow", "MT_WalkForward")
    clips = replay("--motion", PROJECT, *names)
    slow, walk = (clips[name] for name in names)
    require(slow["CacheIndex"] == walk["CacheIndex"] and walk["movement"] and
            all(c["CropStartTime"] == c["CropEndTime"] == 0 for c in clips.values()),
            "Expected stock uncropped shared walk movement")
    keys = walk["movement"]["translations"]
    require(len(keys) == 1 and keys[0][0] > 0, "Expected one walk translation key")
    duration, *end = keys[0]
    samples = []
    for pair in measure(rows, target):
        if "localAdvance" not in pair or "generatedRoot" not in pair:
            continue
        current = rows[pair["seq"]]["frame"]["clips"]
        if any(c["time"] > duration or c["time"] < 0 for c in current):
            continue
        # Local time already includes synchronization. Applying playbackSpeed again double counts it.
        pair["animdataTravel"] = [t * math.hypot(*end) / duration for t in pair["localAdvance"]]
        samples.append(pair)
    require(samples, "No continuous non-wrapping generated walk intervals")
    state = result["speed"]
    require(state["project"] == PROJECT and state["state"] == 0, "No state 0 MOVT observation")
    report = dict(project=PROJECT, state=0, movt=result["movt"], clips=clips, intervals=samples)
    (OUT / "walk-comparison.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    print(f"{len(samples)} walk intervals, animdata key {walk['CacheIndex']}, {duration}s, {math.hypot(*end):.4f} units")
    for pair in samples:
        if pair["changed"]:
            print(f"{pair['form']} {pair['query']} -> {pair['seq']}: animdata {pair['animdataTravel']}, "
                  f"blend extracted {pair['generatedRoot']}, actor {pair['travel']:.6f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true", help="offline: join animdata.json and motion.jsonl")
    path = OUT / "animdata.json"
    if parser.parse_args().compare:
        result = json.loads(path.read_text())
        check(result)
        compare(result)
    else:
        result = {}
        with sandbox(), test_cell():
            observe(check_ledger(), lambda *args: trace(*args, result), log_name="animdata.log")
        check(result)
        path.write_text(json.dumps(result, indent=2, allow_nan=False))
        print(result)
