"""Launch the bounded third-person inspector in a disposable QASmoke game."""
import argparse
import json
import math
import statistics
import subprocess
from pathlib import Path

from contact import capture
from preview import OUT, REPLAY
from verify import EXE, require


def verify_walk(data, rows):
    poses = {p["seq"]: p for p in data["poses"]}
    frames = [r for r in rows if r["project"] == "DefaultMale" and r["seq"] in poses]
    require(len(frames) >= 500, "Incomplete MOVT walk")
    for label, start, end, factor in [("stock", 50, 120, 1), ("preview", 210, 330, .75), ("undo", 430, 510, 1)]:
        window = frames[start:end]
        elapsed = distance = 0
        requests = []
        for a, b in zip(window, window[1:]):
            pose = poses[b["seq"]]
            x, y = a["frame"], b["frame"]
            require(y["graph"] == x["graph"] and y["step"] == x["step"]+1 and 0 < y["dt"] < .1,
                    "Discontinuous walk")
            require(abs(pose["walk"]-82.503) < .001 and b["sampled"] == b["effective"],
                    "Cache or speed curve changed during MOVT preview")
            elapsed += y["dt"]
            distance += math.dist(x["position"][:2], y["position"][:2])
            requests.append(pose["request"])
        request = statistics.median(requests)
        print(f"{label}: request {request:.4f}, world {distance/elapsed:.4f} u/s")
        require(abs(request-82.503*.58*factor) < .01 and abs(distance/elapsed-request) < .5,
                "MOVT preview did not propagate to the controller and world")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    tests = parser.add_mutually_exclusive_group()
    tests.add_argument("--smoke", action="store_true", help="exercise the controls automatically")
    tests.add_argument("--movt-smoke", action="store_true", help="measure movement limits during a controlled walk")
    parser.add_argument("--screenshot", type=Path, help="save one preview frame as a new PNG")
    args = parser.parse_args()
    if args.movt_smoke and args.screenshot:
        parser.error("--screenshot requires a graph preview")
    name = "inspector-movt" if args.movt_smoke else "inspector-smoke" if args.smoke else "inspector"
    capture(name, 0, 3 if args.smoke or args.movt_smoke else 2, args.screenshot, movt=args.movt_smoke)
    data = json.loads((OUT / (name + ".json")).read_text())
    require(data["done"] == 1 and data["draws"] > 0, "No completed inspector session")
    if args.movt_smoke:
        verify_walk(data, [json.loads(line) for line in (OUT / (name + ".jsonl")).read_text().splitlines()])
        subprocess.run(["dotnet", str(REPLAY), str(EXE.parent / "Data"), str(OUT / (name + ".jsonl"))], check=True)
    elif args.smoke:
        rows = [json.loads(line) for line in (OUT / (name + ".jsonl")).read_text().splitlines()]
        walk = [r for r in rows if r["project"] == "DefaultMale" and r["goal"] > 0]
        changes = [(r["phase"], r["editedX"]) for r in walk]
        transitions = [c for i, c in enumerate(changes) if not i or c != changes[i-1]]
        print("Phase and X:", transitions)
        require(transitions == [(0, 70), (1, 70), (1, 70.5), (1, 70), (2, 70), (2, 76)],
                "Inspector command sequence failed")
        subprocess.run(["dotnet", str(REPLAY), str(EXE.parent / "Data"), "--preview", "14",
                        str(OUT / (name + ".jsonl"))], check=True)
