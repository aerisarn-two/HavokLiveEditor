"""Join per-limb HKX phases to measured, consecutive SKSE updates."""
import argparse
from collections import Counter
import json
import math

import numpy as np

from stance import CUTS, FEET, OUT, detect, inventory, require


def load(name):
    data = json.loads((OUT/(name+".json")).read_bytes())
    require(data["mode"] == 7 and data["done"] == 1 and data["key"] in (2434, 2435), "Wrong trial")
    queries = list(map(json.loads, (OUT/(name+".jsonl")).read_text().splitlines()))
    rows = sorted(queries+data["graphOnly"], key=lambda r: r["seq"])
    require(len({r["seq"] for r in rows}) == len(rows), "Duplicate updates")
    poses = {p["seq"]: p for p in data["poses"]}
    if data["key"] == 2434:
        poses = {k: dict(projected=p["flags"], direct=0, supports=p["hooves"]) for k, p in poses.items()}
    return data, rows, poses


def straight(r, pose, mask):
    f = r.get("frame") or {}
    if (not pose or pose["direct"] | pose["projected"] != mask or not r.get("enabled") or
            not (r["direction"] == 0 or .9999 <= r["direction"] < 1) or
            r["goal"] < 10 or not 0 < f.get("dt", 0) <= .035 or
            f.get("after") != r["effective"] or "revision" in r or "clips" not in f or "output" not in f):
        return False
    a, b = f["clips"]
    return (a["binding"] == b["binding"] and a["knot"] < b["knot"] and
            f["before"] == f["parameter"] and f["output"]["weight"] == f["weight"] and
            abs((f["parameter"]-a["knot"])/(b["knot"]-a["knot"])-f["weight"]) < 1e-5)


def windows(rows, poses, mask):
    run = []
    for r in rows:
        f = r["frame"]
        if not straight(r, poses.get(r["seq"]), mask):
            if run:
                yield run
            run = []
            continue
        if run:
            prev = run[-1]["frame"]
            if (prev["graph"] != f["graph"] or prev["step"]+1 != f["step"] or
                    run[-1]["effective"] != f["parameter"] or run[-1]["state"] != r["state"] or
                    prev["binding"] != f["binding"] or abs(r["goal"]/run[0]["goal"]-1) > .02 or
                    any(a["knot"] != b["knot"] for a, b in zip(prev["clips"], f["clips"]))):
                yield run
                run = []
        run.append(r)
    if run:
        yield run


def settled(rows, duration):
    """Split at clock transitions and ground steps, without looking at slip."""
    run = []
    for r in rows:
        if run:
            f, g = run[-1]["frame"], r["frame"]
            a, b = f["clips"]
            if min(a["playback"], b["playback"]) <= 0:
                return
            rate = 1/((1-f["weight"])/a["playback"]+f["weight"]/b["playback"])
            actual = ((g["local"]-f["local"]) % duration)/g["dt"]
            if abs(rate-actual) > .002 or abs(g["position"][2]-f["position"][2]) > .25:
                if len(run) >= 20:
                    yield run
                run = []
        run.append(r)
    if len(run) >= 20:
        yield run


def measure(rows, poses, clip):
    project = clip["project"]
    frames = [r["frame"] for r in rows]
    duration = clip["duration"]
    dt = np.array([f["dt"] for f in frames[1:]])
    time = np.array([f["local"] for f in frames])
    advance = np.diff(time) % duration
    other = np.array([f["clips"][0]["time"] for f in frames])
    if (advance.sum() < 1.5*duration or np.max(abs(advance - np.diff(other) % duration)) > .0001 or
            np.any(advance <= 0) or np.any(advance > .1*duration)):
        return "short or unsynchronised"
    pos = np.array([f["position"] for f in frames])
    path = np.diff(pos[:, :2], axis=0)
    length = np.linalg.norm(path, axis=1).sum()
    line = pos[-1, :2]-pos[0, :2]
    speed = length/dt.sum()
    if (length <= 0 or np.linalg.norm(line) < .995*length or np.ptp(pos[:, 2]) > 2 or
            np.max(np.linalg.norm(path, axis=1)/dt) > speed*1.3):
        return "turn, slope or discontinuity"
    forward = line/np.linalg.norm(line)
    ids = FEET[project]
    world = np.array([poses[r["seq"]]["supports"][:len(ids)] for r in rows])
    model = np.array(clip["positions"])[:, ids]
    relative = world-pos[:, None, :]
    correlations = []
    for axis, actual in ((1, relative[:, :, :2] @ forward), (2, relative[:, :, 2])):
        for i in range(len(ids)):
            predicted = np.interp(time, np.linspace(0, duration, len(model)), model[:, i, axis])
            if np.ptp(actual[:, i]) < .1 or np.ptp(predicted) < .1:
                return "flat trajectory"
            correlations.append(float(np.corrcoef(predicted, actual[:, i])[0, 1]))
    if not min(correlations) >= .85:
        return "pose/phase mismatch"
    velocity = np.diff(world[:, :, :2], axis=0)/dt[:, None, None]
    cuts = []
    for cut in CUTS:
        phases = detect(model, cut)
        limbs = []
        for i, spans in enumerate(phases):
            support = np.zeros(len(dt), dtype=bool)
            for w in spans:
                # The full interval must fit, including a contact through phase zero.
                support |= ((time[:-1]/duration-w["start"]) % 1 + advance/duration <= w["length"])
            if support.sum() < 4:
                return "too few planted intervals"
            v = velocity[support, i]
            slip = float(np.linalg.norm(v, axis=1).mean())
            swing = float(np.linalg.norm(velocity[~support, i], axis=1).mean())
            z = relative[:-1, i, 2]
            if not (slip < .5*swing and np.median(z[support]) < np.median(z[~support])):
                return "support not distinct from swing"
            limbs.append(dict(count=len(v), slip=slip, outside=swing, signed=float(np.mean(v @ forward))))
        cuts.append(dict(cut=cut, limbs=limbs, slip=sum(l["slip"] for l in limbs)/len(limbs)))
    return dict(first=rows[0]["seq"], last=rows[-1]["seq"], state=rows[0]["state"],
                clip=clip["name"], binding=clip["binding"], goal=float(np.mean([r["goal"] for r in rows])),
                world=float(speed), clock=float(advance.sum()/dt.sum()), cycles=float(advance.sum()/duration),
                minCorrelation=min(correlations), cuts=cuts)


def analyze(name, clips):
    data, rows, poses = load(name)
    results = {}
    for project in data.get("rigs", ["HorseProject"]):
        form = next(k for k, v in data["roster"].items() if v["project"] == project)
        actor = [r for r in rows if r["form"] == form]
        require(actor and all(r["project"] == project for r in actor), "Unexpected graph")
        mask = (1 << len(FEET[project]))-1
        hits = [poses[r["seq"]] for r in actor if r["seq"] in poses]
        counts = Counter((p["direct"], p["projected"]) for p in hits)
        (direct, projected), count = counts.most_common(1)[0]
        require(not direct & projected and count == len(hits), "Unstable markers")
        checks, reasons = [], Counter()
        runs = list(windows(actor, poses, mask))
        for window in runs:
            if len(window) < 20:
                continue
            binding = window[0]["frame"]["binding"]
            match = [raw for raw, s in clips[project].values() if s["binding"] == binding and s["stable"]]
            if len(match) != 1:
                reasons["no stable clip"] += 1
                continue
            parts = list(settled(window, match[0]["duration"]))
            if not parts:
                reasons["clock or ground transitions"] += 1
            for part in parts:
                result = measure(part, poses, match[0])
                if isinstance(result, str):
                    reasons[result] += 1
                else:
                    checks.append(result)
        results[project] = dict(trial=name, poses=count, direct=direct.bit_count(), projected=projected.bit_count(),
                                moving=sum(r.get("goal", 0) > 10 for r in actor),
                                longest=max(map(len, runs), default=0), checks=checks, rejected=reasons)
    return results, sum("sampled" in r for r in rows)


def compare(project, proposal, clips, suffix=""):
    """Compare every qualifying window; never select a run by its measured gain."""
    state, point = proposal["state"], proposal["point"]
    pair = {}
    for mode in ("stock", "preview"):
        name = f"stride-{project}-{state}-{point}-{mode}{suffix}"
        data, rows, _ = load(name)
        actor = next(iter(data["roster"]))
        require(data["key"] == 2435 and len(data["rigs"]) == 1 and project in data["rigs"],
                "Not a single-project course")
        for r in rows:
            if r.get("sampled") != r.get("effective"):
                require(mode == "preview" and r["form"] == actor and r["project"] == project and
                        r["frame"]["graph"] == r["actorEdit"]["graph"] and r["actorEdit"]["form"] == actor and
                        r["actorEdit"]["heading"] == 0 and r["actorEdit"]["point"] == point and
                        r["state"] == state and abs(r["actorEdit"]["x"]-proposal["x"]) < .0001,
                        "Unexpected effective change")
        result, _ = analyze(name, clips)
        by_seq = {r["seq"]: r for r in rows if r["form"] == actor}
        checks = []
        for c in result[project]["checks"]:
            if (c["state"] != state or c["binding"] != proposal["binding"] or
                    abs(c["goal"]/proposal["y"]-1) > .02):
                continue
            if not all((r["effective"] != r["sampled"]) == (mode == "preview")
                       for k, r in by_seq.items() if c["first"] <= k <= c["last"]):
                continue
            checks.append(c)
        pair[mode] = dict(trial=name, checks=checks, rejected=result[project]["rejected"],
                          hits=sum(r.get("effective") != r.get("sampled") for r in rows),
                          queries=sum("sampled" in r for r in rows))
        if checks:
            pair[mode].update(world=float(np.mean([c["world"] for c in checks])),
                              clock=float(np.mean([c["clock"] for c in checks])),
                              slip=[float(np.mean([c["cuts"][i]["slip"] for c in checks])) for i in range(len(CUTS))])
    a, b = pair["stock"], pair["preview"]
    if not a["checks"] or not b["checks"]:
        pair["status"] = "insufficient matching strides"
    elif abs(a["world"]/b["world"]-1) > .01:
        pair["status"] = "pace mismatch"
    elif (a["clock"]-b["clock"])*(proposal["oldX"]-proposal["x"]) <= 0:
        pair["status"] = "unexpected clock"
    elif all(new < old*.99 for old, new in zip(a["slip"], b["slip"])):
        pair["status"] = "lower measured slip"
    else:
        pair["status"] = "no consistent improvement"
    return pair


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", action="store_true", help="check all complete stock/preview pairs")
    parser.add_argument("names", nargs="*")
    args = parser.parse_args()
    info, clips = inventory()
    if args.pairs:
        pairs = {}
        for project, record in info.items():
            for proposal in record["proposals"]:
                base = f'{project}-{proposal["state"]}-{proposal["point"]}'
                for suffix in ("", "-repeat"):
                    if all((OUT/f"stride-{base}-{mode}{suffix}.json").exists() for mode in ("stock", "preview")):
                        pair = compare(project, proposal, clips, suffix)
                        pairs[base+suffix] = pair
                        print(base+suffix, pair["status"], *(pair[m].get("slip") for m in ("stock", "preview")))
        require(pairs, "No captured A/B pairs")
        (OUT/"stance-pairs.json").write_text(json.dumps(pairs, indent=2, allow_nan=False)+"\n")
        raise SystemExit(0)
    results = {}
    queries = 0
    for name in args.names or [f"stride-{i}" for i in range(1, 13)]:
        results[name], total = analyze(name, clips)
        queries += total
        for p, r in results[name].items():
            print(name, p, r["direct"], r["projected"], r["longest"], dict(r["rejected"]),
                  [(w["clip"], round(w["minCorrelation"], 3), round(w["world"], 2), round(w["clock"], 4),
                    [round(c["slip"], 2) for c in w["cuts"]]) for w in r["checks"]])
    print(queries, "queries")
    (OUT/"stance-live.json").write_text(json.dumps(results, indent=2, allow_nan=False)+"\n")
