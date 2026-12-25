"""Verify the sampled variable, active walk ladder, POV and model refresh on AE 1.7.104."""
import argparse
import json
import math
import re
import struct
import subprocess

from preview import MOTION, OUT, PROJECT, REPLAY, frame_at, publish, samples, sandbox
from speed import test_cell
from verify import EXE, check_ledger, observe, require


def register(command, name):
    return int(command(f"print ${name}").strip(), 16)


def measure(rows, target):
    """Require consecutive updates on the same graph as well as actor and project."""
    previous = {}
    effects = []
    for row in rows:
        key = row["form"], row["project"]
        old = previous.get(key)
        previous[key] = row
        frame = row["frame"]
        if not old or not old["frame"] or not frame or "clips" not in frame or frame["dt"] <= 0:
            continue
        prior = old["frame"]
        if not (frame["graph"] and frame["graph"] == prior["graph"] and frame["step"] == prior["step"] + 1 and
                row["project"] == PROJECT and old["state"] == row["state"] == 0 and
                old["effective"] == prior.get("after") == frame["before"] == frame["parameter"] and
                frame["after"] == row["effective"]):
            continue
        low, high = frame["clips"]
        if (low["name"], high["name"]) != ("MT_WalkForwardSlow", "MT_WalkForward"):
            continue
        span = high["knot"] - low["knot"]
        require(span > 0, "Invalid walk interval")
        observed = frame["weight"]
        expected = (old["effective"] - low["knot"]) / span
        if not (0 <= observed <= 1 and abs(observed - expected) <= 1e-5):
            continue
        stock = (old["sampled"] - low["knot"]) / span
        changed = old["effective"] != old["sampled"]
        require(not changed or (old["form"] == target and old["phase"] == 1), "Out-of-scope motion edit")
        report = dict(seq=row["seq"], query=old["seq"], form=row["form"], phase=old["phase"],
                      changed=changed, goal=old["goal"], original=old["sampled"], parameter=frame["parameter"],
                      stockWeight=stock, weight=observed, dt=frame["dt"],
                      travel=math.dist(prior["position"], frame["position"]),
                      root=[math.hypot(*clip["root"]) for clip in frame["clips"]],
                      playback=[clip["playback"] for clip in frame["clips"]],
                      control=[clip["control"] for clip in frame["clips"]])
        output = frame.get("output")
        if output and output["weight"] == observed:
            report["generatedRoot"] = math.hypot(*output["root"])
        if "clips" in prior and all(a["name"] == b["name"] and a["binding"] == b["binding"]
                                    for a, b in zip(prior["clips"], frame["clips"])):
            delta = [b["time"] - a["time"] for a, b in zip(prior["clips"], frame["clips"])]
            if min(delta) >= 0:
                report["localAdvance"] = delta
        effects.append(report)
    return effects


def trace(va, command, pointer, session, curves, requested):
    def stop_at(address):
        response = command(f"break *{address:#x}")
        bp = re.search(r"Breakpoint (\d+) at ", response)
        require(bp, response)
        return int(bp[1])

    def resume():
        response = command("cont", 90)
        bp = re.search(r"Stopped on breakpoint (\d+) at ", response)
        if not bp:
            command("bt")
            raise RuntimeError(response[-600:])
        return int(bp[1])

    # 63587 calls graph slot 5. RDI still holds the owner at the next instruction.
    finish = stop_at(va[63587] + 0x4e5)
    require(resume() == finish, "No graph update")
    command("bt")
    player = pointer(va[403521])
    camera = pointer(va[400802])
    require(pointer(player) == va[208040] and pointer(camera) == va[214859], "Unexpected singleton type")
    # Filter by low word in WineDbg; verify the entire pointer before using it.
    require(not command(f"condition {finish} *(unsigned int*)($rdi+0x210) == {player & 0xffffffff:#x}").strip(),
            "Unable to filter player updates")
    actions = {stop_at(va[key]): (i, key) for i, key in enumerate((50796, 50790, 40255), 1)}
    hits = set()
    views = {}
    graphs = {}
    camera_log = []
    points = curves[0]["Points"]
    require(curves[0]["Direction"] == 0 and points[3]["X"] == 76, "Unexpected stock walk curve")
    previous = struct.unpack("<f", struct.pack("<f", curves[-1]["Direction"]))[0]
    target = None
    phase = 0
    undo_at = None
    baseline = None
    stage = 0
    steps = 0
    checked = 0
    rows = []
    def eligible(row):
        return (row["project"] == PROJECT and row["state"] == 0 and row["enabled"] and
                not row["player"] and (row["direction"] == 0 or previous < row["direction"] < 1) and
                points[2]["Y"] < row["goal"] < points[4]["Y"])

    def confirmed():
        return [e for e in measure(rows, target) if "generatedRoot" in e and eligible(rows[e["query"]])]

    for _ in range(1500):
        bp = resume()
        if bp in actions:
            action, key = actions[bp]
            require(register(command, "rcx") == (player if action == 3 else camera), "Unexpected receiver")
            if action == 3:
                require(register(command, "rdx") & 255 == 0, "Unexpected weight update")
            command("bt")
            hits.add(action)
            print("Main thread call", key, hex(va[key]), flush=True)
            continue
        require(bp == finish, f"Unexpected stop {bp}")
        wrapper = register(command, "rdi")
        if pointer(wrapper + 0x210) != player:
            continue
        require(pointer(wrapper) == va[232870], "Unknown player wrapper")
        graph = pointer(wrapper + 0x208)
        require(pointer(graph) == va[220287] and pointer(graph + 0x30) == wrapper, "Lost player backlink")
        ident = (wrapper, graph, pointer(graph + 0xd8))
        token = graphs.setdefault(ident, len(graphs) + 1)
        view = pointer(camera + 0x28)
        pov = "first" if view == pointer(camera + 0xb8) else "third" if view == pointer(camera + 0x100) else "other"
        request, completed = struct.unpack_from("<II", session, MOTION)
        count, = struct.unpack_from("<I", session, 8)
        if count == checked:
            continue
        # Generation may follow the graph update on another worker.
        for r in rows[-32:]:
            if "clips" in r["frame"] and "output" not in r["frame"]:
                r["frame"] = frame_at(session, r["seq"])
        for r in samples(session, start=checked):
            if r["seq"] != checked or not r["frame"]:
                break
            checked += 1
            rows.append(r)
        label = f"{completed}:{pov}"
        if token not in views.setdefault(label, []):
            views[label].append(token)
            camera_log.append(dict(seq=count, stage=completed, view=pov, graph=token))
            print("Camera", camera_log[-1], flush=True)
        if request != completed:
            continue
        steps += 1
        next_request = 0
        if stage == 0 and pov == "first" and steps >= 6:
            next_request = 1
        elif stage == 1 and completed == 1 and pov == "third":
            if phase == 0:
                for row in reversed(rows[-24:]):
                    frame = row["frame"]
                    if (eligible(row) and requested in (None, row["form"]) and "clips" in frame and
                        frame.get("after") == row["sampled"]):
                        target = row["form"]
                        baseline = row["seq"]
                        publish(session, int(target, 16), 0, PROJECT, previous, 0, points, 3, 70)
                        phase = 1
                        print("Preview armed", target, "at", count, flush=True)
                        break
            elif phase == 1:
                changed = [e for e in confirmed() if e["changed"]]
                peer = any(r["phase"] == 1 and r["form"] != target and eligible(r) for r in rows)
                if changed and peer:
                    struct.pack_into("<I", session, 4, 2)
                    phase = 2
                    undo_at = count
                    print("Confirmed edited blend", changed[-1], flush=True)
            elif count > undo_at:
                restored = [e for e in confirmed() if e["form"] == target and e["phase"] == 2]
                if restored:
                    print("After undo", restored[-1], flush=True)
                    next_request = 2
        elif stage == 2 and completed == 2 and pov == "first" and steps >= 12:
            next_request = 3
        elif stage == 3 and completed == 3 and steps >= 45:
            break
        if next_request:
            stage = next_request
            steps = 0
            struct.pack_into("<I", session, MOTION, stage)
    rows = list(samples(session))
    require(all(i == r["seq"] for i, r in enumerate(rows)) and len(rows) == count, "Missing sample")
    effects = measure(rows, target)
    summary = dict(target=target, baseline=baseline, undo=undo_at, camera=camera_log, calls=sorted(hits),
                   samples=len(rows), effects=effects)
    (OUT / "motion-report.json").write_text(json.dumps(summary, indent=2))
    require(phase == 2 and any(e["changed"] for e in confirmed()) and
            any(e["phase"] == 2 and e["form"] == target for e in confirmed()),
            f"No qualifying generated preview and undo for {target}, phase={phase}")
    require(hits == {1, 2, 3} and completed == 3 and "2:first" in views and "1:third" in views,
            "POV or refresh incomplete")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--actor", type=lambda s: f"{int(s, 16):08X}", help="stock female NPC FormID")
    args = parser.parse_args()
    addresses = check_ledger()
    replay = ["dotnet", str(REPLAY), str(EXE.parent / "Data")]
    curves = json.loads(subprocess.check_output([*replay, "--curves", PROJECT, "0"]))
    path = OUT / "motion.jsonl"
    with sandbox() as session, test_cell():
        try:
            observe(addresses, lambda *params: trace(*params, session, curves, args.actor), log_name="motion.log")
            target, = struct.unpack_from("<I", session, 20)
        finally:
            if session[16] == 1:
                with path.open("w") as stream:
                    for row in samples(session):
                        stream.write(json.dumps(row, allow_nan=False) + "\n")
    subprocess.run([*replay, "--preview", f"{target:08X}", str(path)], check=True)
