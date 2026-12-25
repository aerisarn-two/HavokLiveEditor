"""Compare stock and edited HorseProject curves on a paced QASmoke path."""
import argparse
import json
import math
from statistics import mean, median

from actors import capture, replay_capture
from preview import OUT
from verify import require


def measure(data, rows, stock):
    require(data["mode"] == 7 and data["key"] == 2434 and data["done"] == 1, "Wrong experiment")
    require(len({r["form"] for r in rows}) == 1, "Expected one horse")
    actor = rows[0]["form"]
    require(data["roster"][actor]["id"] == "EncHorseGrey", "Unexpected horse")
    limits = [r for r in data["limits"] if r["actor"] == actor and r["target"] == actor]
    require(limits and all(r["movt"] == "0001CF24" and r["scale"] == [1000]*4+[2000]+[1000]*3
                           and abs(r["returned"][4]-250.22) < .001 for r in limits), "Wrong pace control")
    poses = {p["seq"]: p["hooves"] for p in data["poses"] if p["flags"] == 15}
    # One uninterrupted straight trot, excluding acceleration and arrival.
    runs = [[]]
    for r in rows:
        f = r.get("frame") or {}
        if (r.get("state") != 60 or r["direction"] != 0 or not 249 < r["goal"] < 251 or
                [c["name"] for c in f.get("clips", [])] != ["TrotForwardSlow", "TrotForward"]):
            if runs[-1]:
                runs.append([])
            continue
        runs[-1].append(r)
    window = max(runs, key=len)
    require(len(window) >= 60, "No sustained straight trot")
    for r in window:
        f = r["frame"]
        require(r["enabled"] and f["variable"] == 53 and f["after"] == r["effective"] and
                r["seq"] in poses and "revision" not in r, "Incomplete pose or graph write")
        if stock:
            require("actorEdit" not in r and r["sampled"] == r["effective"], "Edited control")
        else:
            require(r.get("actorEdit") == dict(form=actor, graph=f["graph"], point=12, state=60,
                                               heading=0, x=270) and r["effective"] < r["sampled"],
                    "Missing local point edit")
    events = [t for t in data["tags"] if window[0]["seq"] <= t["seq"] <= window[-1]["seq"]]
    require({"FootFront", "FootBack"} <= {t["tag"] for t in events}, "Missing trot events")
    elapsed = travel = advance = 0
    drift = {offset: [[] for _ in range(4)] for offset in (-.25, 0, .25, .5)}
    weights, rates, errors, baseline = [], [], [], []
    for query, blend, clock in zip(window, window[1:], window[2:]):
        a, b, c = (r["frame"] for r in (query, blend, clock))
        dt = c["dt"]
        require(a["graph"] == b["graph"] == c["graph"] and a["step"]+2 == b["step"]+1 == c["step"]
                and 0 < dt < .035, "Graph gap or throttled animation")
        lo, hi = b["clips"]
        require(lo["binding"] == hi["binding"] == 41 and lo["knot"] == 214 and
                abs(hi["knot"]-303.906) < .001 and abs(lo["playback"]-.704) < 1e-5 and hi["playback"] == 1,
                "Unexpected speed ladder")
        width = hi["knot"]-lo["knot"]
        weight = (query["effective"]-lo["knot"])/width
        require(b["before"] == b["parameter"] == query["effective"] and abs(b["weight"]-weight) < 1e-6
                and b["output"]["weight"] == b["weight"] and b["output"]["parameter"] == b["after"],
                "Edited sample did not drive next blend")
        weights.append(b["weight"])
        baseline.append((query["sampled"]-lo["knot"])/width)
        # Both bindings run the same 0.6 s loop. Its advance uses the previous
        # update's weighted cycle duration, not a weighted sum of playback speeds.
        predicted = 1 / ((1-b["weight"])/lo["playback"] + b["weight"]/hi["playback"])
        steps = [(v["time"]-u["time"]) % .6 for u, v in zip(b["clips"], c["clips"])]
        require(max(steps) < .05 and abs(steps[0]-steps[1]) < 1e-5, "Trot clocks diverged")
        errors.append(abs(steps[1]/dt-predicted))
        rates.append(steps[1]/dt)
        elapsed += dt
        advance += steps[1]
        travel += math.dist(b["position"][:2], c["position"][:2])
        for i, (start, end) in enumerate(zip(poses[blend["seq"]], poses[clock["seq"]])):
            height = max(start[2]-b["position"][2], end[2]-c["position"][2])
            for offset, limbs in drift.items():
                if height < (5.5 if i < 2 else 7.0) + offset:
                    limbs[i].append(math.dist(start[:2], end[:2])/dt)
    require(max(errors) < .001 and abs(travel/elapsed-250) < 2, "Clock or travel outside trot bounds")
    require(all(limb for limbs in drift.values() for limb in limbs), "Missing low-hoof intervals")
    return dict(stock=stock, first=window[0]["seq"], last=window[-1]["seq"], intervals=len(rates),
                seconds=elapsed, distance=travel, world=travel/elapsed, clock=advance/elapsed,
                maxRateError=max(errors), weight=mean(weights), sameGoalsStockWeight=mean(baseline),
                goal=mean(r["goal"] for r in window), effective=mean(r["effective"] for r in window),
                lowHoof={str(k): median(v for limb in limbs for v in limb) for k, limbs in drift.items()},
                lowCounts=[len(limb) for limb in drift[0]], limbMedians=[median(limb) for limb in drift[0]])


def analyze(name, stock):
    trace = replay_capture(name)
    data = json.loads((OUT / (name + ".json")).read_bytes())
    rows = [r for line in trace.read_text().splitlines() if (r := json.loads(line))["project"] == "HorseProject"]
    result = measure(data, rows, stock)
    (OUT / f"{name}-report.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(name, result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--stock", action="store_true")
    parser.add_argument("--stop-path", action="store_true")
    parser.add_argument("--trial", type=int)
    parser.set_defaults(project="HorseProject", creatures=None, curve_smoke=False, gallery=False,
                        screenshot=True, smoke=False, movt_smoke=False, fraction=.60, limit=2000)
    args = parser.parse_args()
    name = f"horse-{args.trial}" if args.trial else ("horse-stock" if args.stock else "horse-preview")
    if not args.offline:
        capture(args, name, gait="ChickenProject")
    analyze(name, args.stock)
