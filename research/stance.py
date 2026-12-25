"""Find cyclic support phases in stock forward clips; fit isolated, reversible X previews."""
import argparse
from collections import defaultdict
import hashlib
import json
import math
import subprocess

import numpy as np

from preview import OUT, REPLAY
from stride_course import FEET, OTHER, markers
from verify import EXE, require


CUTS = (.12, .18, .24)


def extract():
    for option, name in (("--rigs", "stride-rigs.json"), ("--actor-curves", "stride-curves.json"),
                         ("--strides", "strides.jsonl")):
        dest = OUT / name
        temp = dest.with_suffix(".tmp")
        with temp.open("wb") as stream:
            subprocess.run(["dotnet", str(REPLAY), str(EXE.parent / "Data"), option], stdout=stream, check=True)
        temp.replace(dest)


def arcs(mask):
    """Keep sustained supports, including cyclic seams and multi-step loops."""
    starts = np.flatnonzero(mask & ~np.roll(mask, 1))
    runs = []
    for start in starts:
        length = int(np.argmax(~np.roll(mask, -start)))
        if max(2, len(mask)*.06) <= length <= .78*len(mask):
            runs.append((int(start), length))
    return runs


def detect(xyz, cut):
    # Intervals, not samples. No reference speed or assumed left/right event
    # timing enters selection. A stationary low bone cannot establish stance.
    n = len(xyz)-1
    if n < 8 or not np.isfinite(xyz).all():
        return None
    z = xyz[:, :, 2]
    lift = np.ptp(z, axis=0)
    span = np.ptp(xyz[:, :, 1], axis=0)
    if np.any(span < 1) or np.any(lift < np.maximum(.25, .02*span)):
        return None
    if np.any(np.linalg.norm(xyz[0]-xyz[-1], axis=1) > .10*span):
        return None
    delta = np.diff(xyz, axis=0)
    ok = (np.maximum(z[1:], z[:-1]) <= z.min(axis=0)+cut*lift) & (delta[:, :, 1] < 0)
    windows = []
    for limb, mask in enumerate(ok.T):
        spans = []
        for start, length in arcs(mask):
            d = delta[np.arange(start, start+length) % n, limb, :]
            if -d[:, 1].sum() >= .20*span[limb]:
                spans.append(dict(start=start/n, length=length/n, stride=float(-n*d[:, 1].mean())))
        if not spans:
            return None
        windows.append(spans)
    return windows


def scan(clip):
    xyz = np.asarray(clip["positions"])[:, FEET[clip["project"]]]
    windows = [detect(xyz, cut) for cut in CUTS]
    phases = windows[1] or [w[0] if (w := detect(xyz[:, i:i+1], CUTS[1])) else [] for i in range(xyz.shape[1])]
    result = dict(name=clip["name"], binding=clip["binding"], duration=clip["duration"],
                  frames=len(xyz)-1, phases=phases, stable=False)
    if not all(windows):
        return result
    for limb in zip(*windows):
        centers = [[w["start"]+w["length"]/2 for w in steps] for steps in limb]
        for group in centers:
            if len(group) != len(centers[1]) or any(
                    min(abs(math.remainder(c-ref, 1)) for ref in centers[1]) > .10 for c in group):
                return result
    result["stable"] = True
    return result


def error_grid(xyz, lengths, goal, cut):
    """Mean XY speed in stance, giving each limb equal weight."""
    phases = detect(xyz, cut)
    n = len(xyz)-1
    velocity = np.diff(xyz[:, :, :2], axis=0)*n
    costs = []
    for i, spans in enumerate(phases):
        frames = np.concatenate([(round(n*w["start"])+np.arange(round(n*w["length"]))) % n for w in spans])
        drift = velocity[frames, i, :][None, :, :] / lengths[:, None, None] + [0, goal]
        costs.append(np.linalg.norm(drift, axis=2).mean(axis=1))
    return np.mean(costs, axis=0)


def segment(ladder, x, goal):
    for a, b in zip(ladder["steps"], ladder["steps"][1:]):
        lo, hi = a["Weight"], b["Weight"]
        if not lo < x-.0404 < hi or not x < hi:
            continue
        w = (x-.0404-lo)/(hi-lo)
        duration = (1-w)*a["Duration"] + w*b["Duration"]
        distance = np.linalg.norm((1-w)*np.array(a["travel"]) + w*np.array(b["travel"]))
        if duration > 0 and abs(distance/duration-goal) < .02:
            return (a["Animation"], b["Animation"], lo, hi, a["Duration"], b["Duration"])


def fit(project, rig, states, clips):
    """Only clock changes: no extrapolation across gaits, locomotion keys or rungs."""
    ladders = [l for l in rig["ladders"] or [] if l["Synchronised"] and "forward" in l["Name"].lower()
               and not any(s in l["Name"].lower() for s in ("right", "left", "swim", "levitate", "fly"))]
    for state in states:
        forward = state["Records"][0]
        points = forward["Points"]
        if forward["Direction"] != 0 or any(a["Y"] > b["Y"] for a, b in zip(points, points[1:])):
            continue
        for i, (left, p, right) in enumerate(zip(points, points[1:], points[2:]), 1):
            x, goal = p["X"], p["Y"]
            if not left["Y"] < goal < right["Y"] or not left["X"] < x < right["X"] or goal < 10:
                continue
            matches = {s for l in ladders if (s := segment(l, x, goal))}
            if len(matches) != 1:
                continue
            name, other, lo, hi, slow, fast = matches.pop()
            if not name or name != other or not 0 < fast < slow or name.lower() not in clips:
                continue
            raw, stats = clips[name.lower()]
            if not stats["stable"]:
                continue
            xyz = np.array(raw["positions"])[:, FEET[project]]
            # Only suggest a small first step. Include the exact current point.
            low, high = max(lo, left["X"]), min(hi, right["X"])
            options = x + np.arange(-100, 101)*.1
            options = options[(options > low) & (options < high) & (abs(options-x) <= .08*x)]
            if len(options) < 2:
                continue
            durations = slow+(fast-slow)*(options-lo)/(hi-lo)
            current = np.argmin(abs(options-x))
            stable = abs(durations/durations[current]-1) <= .06
            costs = np.stack([error_grid(xyz, durations, goal, cut) for cut in CUTS])
            gain = costs[:, current, None]-costs
            best = np.argmax(np.where(stable, gain.min(axis=0), -np.inf))
            if not np.all(gain[:, best] > np.maximum(.001*goal, .01*costs[:, current])):
                continue
            yield dict(state=state["Key"], heading=0, point=i, y=goal, oldX=x,
                       x=round(float(options[best]), 5), clip=name, binding=stats["binding"],
                       predictedBefore=float(costs[1, current]), predictedAfter=float(costs[1, best]),
                       minimumGain=float(gain[:, best].min()))


def inventory():
    rigs = json.loads((OUT/"stride-rigs.json").read_bytes())
    curves = json.loads((OUT/"stride-curves.json").read_bytes())
    require(len(rigs) == 49 and rigs.keys() == curves.keys() == FEET.keys() | OTHER.keys(), "Inventory mismatch")
    clips = defaultdict(dict)
    for line in (OUT/"strides.jsonl").read_text().splitlines():
        clip = json.loads(line)
        p = clip["project"]
        if p in FEET:
            require(len(clip["positions"][0]) == len(rigs[p]["bones"]), "Rig changed")
            clips[p][clip["name"].lower()] = clip, scan(clip)
    require(clips.keys() == FEET.keys(), "Missing ground rig")
    result = {}
    for project, rig in rigs.items():
        if project in OTHER:
            result[project] = dict(reason=OTHER[project], clips=[], proposals=[])
            continue
        stats = [s for _, s in clips[project].values()]
        proposals = list(fit(project, rig, curves[project], clips[project]))
        reason = "ground" if rig["ladders"] else "no sampler" if rig["ladders"] is None else "unresolved ladder"
        result[project] = dict(reason=reason, markers=markers(rigs, project), clips=stats, proposals=proposals)
    return result, clips


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extract", action="store_true")
    args = parser.parse_args()
    if args.extract:
        extract()
    result, _ = inventory()
    for project, info in result.items():
        print(project, sum(c["stable"] for c in info["clips"]), "/", len(info["clips"]),
              [(p["point"], p["oldX"], p["x"]) for p in info["proposals"]])
    manifest = dict(projects=result, curves=hashlib.sha256((OUT/"stride-curves.json").read_bytes()).hexdigest())
    (OUT/"stance.json").write_text(json.dumps(manifest, indent=2, allow_nan=False)+"\n")
