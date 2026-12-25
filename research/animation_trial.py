"""Actor-local translation and fresh-process movement and event replay."""
import cmath
import json
import math
from uuid import uuid4

from animation_write import AnimationWriter, FIELDS
from preview import ANIM_REQUEST, OUT
from projects import interpolate
from verify import require


def trajectory(rows, keys, factor, rotations=None):
    """Replay the cache samples, then project agent outputs in the initial actor frame."""
    origin = complex(*rows[0]["position"][:2])
    basis = cmath.exp(1j*rows[0]["yaw"])
    elapsed, agent = 0., 0j
    points = []
    errors, agent_errors = [], []
    def xy(z):
        v = basis*z
        return [v.real,v.imag]
    for i, row in enumerate(rows):
        start = row["time"]-row["dt"]*row["rate"]
        if i:
            prev = rows[i-1]
            require(row["step"] == prev["step"]+1 and row["draw"] <= prev["draw"]+2 and
                    start+.0001 >= prev["time"]-prev["dt"]*prev["rate"] and
                    math.dist(row["position"][:2],prev["position"][:2]) <= 256, "Discontinuous attack")
        require(row["agent"] and 0 < row["dt"] < .25, "Invalid agent sample")
        observed = complex(*row["position"][:2])-origin
        points.append(dict(seconds=elapsed, predicted=xy(agent), world=xy(observed)))
        a = interpolate(keys, max(0,start), False)
        b = interpolate(keys, row["time"], False)
        delta = [(y-x)*row["weight"]*factor for x,y in zip(a,b)]
        errors.append(math.dist(delta,row["delta"]))
        output = complex(*row["agent"][:2])
        if rotations is not None:
            require(row["contributors"] == 1 and row["weight"] > 0, "Expected a single bear clip")
            x,y,z,w = interpolate(rotations,max(0,start),True)
            require(abs(x)+abs(y) < .00001, "Expected only Z rotation")
            turned = complex(*delta[:2]) * complex(w,-z)**2 / row["weight"]
            expected = -turned.conjugate() if row["mirrored"] else turned
            agent_errors.append(abs(expected-output))
        agent += output*cmath.exp(-1j*row["yaw"])
        elapsed += row["dt"]
    require(max(errors) < .002, "Runtime translation differs from cached motion")
    last = points[-1]
    path = dict(steps=len(rows)-1, maxError=max(errors), predicted=math.hypot(*last["predicted"]),
                world=math.hypot(*last["world"]), gap=math.dist(last["predicted"],last["world"]), points=points)
    if agent_errors:
        path.update(agentError=max(agent_errors))
    return path


def travel_trial(args, capture):
    from animation_write import target
    from speed_write import rollback
    args.project = "BearProject"
    root = OUT / "animation-history" / uuid4().hex
    data = root / "Data"
    clips = ["AttackLeft1","AttackLeft1[Mirrored]"]
    stock = next(p for p in json.loads((OUT/"projects.json").read_bytes())["projects"] if p["name"] == args.project)
    motion, = [m for m in stock["motions"] if set(m["names"]) == set(clips)]
    report = []
    try:
        for cold, name in [(False,"travel-preview"),(True,"travel-cold")]:
            if not args.offline:
                writer = AnimationWriter(data, root / name, args.project)
                if cold:
                    require(writer.loose and writer.hash == saved, "Missing shared travel edit")
                capture(args, name, animation=writer, cold=cold)
                if not cold:
                    require(writer.revision == 1, "Missing travel save")
                    saved = writer.hash
            result = json.loads((OUT/(name+".json")).read_bytes())
            anim = result["animation"]
            require(len(result["roster"]) == 2 and
                    {c["Name"] for c in anim["clips"] if c["CacheIndex"] == motion["key"]} == set(clips),
                    "Wrong shared block")
            for i, (form, clip) in enumerate(zip(result["roster"],clips)):
                rows = [r for r in anim["deltas"] if r["actor"] == form and r["clip"] == clip and r["draw"] >= 5]
                scale = .75 if not cold and not i else 1
                require(len(rows) > 10 and all(r["scale"] == scale for r in rows), f"{form}: missing or wrong {clip} preview")
                require(abs(rows[0]["time"]-rows[0]["rate"]*rows[0]["dt"]) < .001 and
                        rows[-1]["time"] >= motion["duration"], "Partial attack")
                factor = .75 if cold else scale
                require(all(r["mirrored"] == bool(i) for r in rows), "Unexpected mirror flag")
                path = trajectory(rows,motion["xyz"],factor,motion["quat"])
                require(path["predicted"] > 5 and path["world"] > 0, "Insufficient travel")
                summary = dict(phase=name, actor=form, clip=clip, key=motion["key"], scale=scale, factor=factor)
                print(summary, {k:v for k,v in path.items() if k != "points"})
                require(path["agentError"] < .002, "Agent XY rotation or mirror mismatch")
                report.append(summary | path)
    finally:
        journal = root / "travel-preview/1.json"
        if not args.offline and journal.exists():
            rollback(data,journal,resolve=target,archive=AnimationWriter.archive)
            require(not target(data).exists(), "Incomplete travel rollback")
    (OUT/"travel-report.json").write_text(json.dumps(report,indent=2,allow_nan=False))


def event_trial(args, capture):
    from event_write import restore
    args.project = "HorseProject"
    root = OUT / "animation-history" / uuid4().hex
    data = root / "Data"
    if not args.offline:
        data.mkdir(parents=True)
    report = {}
    for mode, name, hit, end in [(3,"event-annotation",.566667,1.32533), (4,"event-trigger",.9,1.32533),
                                 (2,"event-synced",.9,1.16)]:
        if not args.offline:
            writer = AnimationWriter(data, root / name, args.project)
            args.event_trial = mode
            capture(args, name, animation=writer, cold=mode == 2)
            require(writer.revision == int(mode != 2), "Missing synchronized save")
        result = json.loads((OUT/(name+".json")).read_bytes())
        anim = result["animation"]
        clip = next(c for c in anim["clips"] if c["Name"] == "Attack2")
        frames = {f["seq"]: f for f in anim["frames"] if f["clip"] == "Attack2"}
        report[name] = {}
        for tag, expected, kind in [("HitFrame",hit,"annotation"), ("returnToDefault",end,"template")]:
            cached = next(e["Time"] for e in clip["Events"] if e["Name"] == tag)
            require(cached == expected, f"{tag}: wrong cache time")
            seen = [frames[t["seq"]] for t in result["tags"] if t["tag"] == tag and t["seq"] in frames]
            require(len(seen) == 2 and {f["actor"] for f in seen} == set(result["roster"]),
                    f"{tag}: missing or duplicate dispatch")
            for f in seen:
                require(not f["truncated"] and -.001 < f["local"]-expected < .06, f"{tag}: dispatch mismatch")
                for source in (kind, "clone"):
                    s, = [s for s in f["sources"] if s["kind"] == source and s["name"] == tag]
                    require(s["relative"] == (kind == "template") and
                            abs(s["time"] + (f["duration"] if s["relative"] else 0) - expected) < .00001,
                            f"{tag}: wrong live {source}")
            report[name][tag] = dict(cache=cached, received=[f["local"] for f in seen])
        print(name,report[name])
    if not args.offline:
        for name in ("event-trigger","event-annotation"):
            restore(data,root / name / "event.json")
        require(not any(p.is_file() for p in data.rglob("*")), "Incomplete archive rollback")
    (OUT/"event-report.json").write_text(json.dumps(report,indent=2))


def events(data, changed):
    anim = data["animation"]
    clip = next(c for c in anim["clips"] if c["Name"] == "Attack2")
    cached = next(e["Time"] for e in clip["Events"] if e["Name"] == "HitFrame")
    require(cached == (.9 if changed else .566667), "Wrong cached HitFrame")
    frames = {f["seq"]: f for f in anim["frames"] if f["clip"] == "Attack2"}
    hits = []
    for event in data["tags"]:
        if event["tag"] != "HitFrame" or event["seq"] not in frames:
            continue
        f = frames[event["seq"]]
        sources = [s for s in f["sources"] if s["name"] == "HitFrame"]
        require(not f["truncated"] and {s["kind"] for s in sources} == {"clone", "annotation"} and
                all(abs(s["time"]-.566667) < .00001 for s in sources) and
                any(s["kind"] == "clone" and s["annotation"] for s in sources),
                "Unexpected HitFrame provenance")
        require(.5666 <= f["local"] <= .62, "HitFrame outside the expected activation window")
        end = next(s for s in f["sources"] if s["kind"] == "template" and s["name"] == "returnToDefault")
        cached_end = next(e["Time"] for e in clip["Events"] if e["Name"] == "returnToDefault")
        require(end["relative"] and abs(f["duration"]+end["time"]-cached_end) < .00001,
                "Relative behavior trigger differs from cached absolute time")
        hits.append(dict(actor=f["actor"], seq=f["seq"], binding=f["binding"], cache=cached,
                         received=f["local"], sources=sources))
    expected = 2 if any(d["scale"] != 1 for d in anim["deltas"]) else 1
    require(all(sum(h["actor"] == actor for h in hits) == expected for actor in data["roster"]),
            "Missing or duplicated actor HitFrame")
    print("HitFrame:", hits[0])
    return hits


def analyze(name, cold, changed=False):
    data = json.loads((OUT / (name + ".json")).read_bytes())
    actors = list(data["roster"])
    rows = data["animation"]["deltas"]
    require(len(actors) == 2 and rows, "Missing animation-driven movement")
    stock = next(p for p in json.loads((OUT/"projects.json").read_bytes())["projects"] if p["name"] == "HorseProject")
    keys = next(m["xyz"] for m in stock["motions"] if "Attack2" in m["names"])
    report = []
    for form in actors:
        for start, end in ([(70, 360)] if cold else [(70, 360), (400, 675)]):
            part = [r for r in rows if r["actor"] == form and start <= r["draw"] < end and r["clip"] == "Attack2"]
            require(len(part) > 5, f"{form}: missing Attack2 reads at {start}")
            scale = .75 if not cold and start == 70 and form == actors[0] else 1
            require(all(r["scale"] == scale for r in part), f"{form}: unexpected preview scope")
            errors = []
            for r in part:
                a = interpolate(keys, max(0, r["time"] - r["dt"]*r["rate"]), False)
                b = interpolate(keys, r["time"], False)
                predicted = [(y-x)*r["weight"]*(.75 if cold else scale) for x, y in zip(a, b)]
                errors.append(math.dist(predicted, r["delta"]))
            report.append(dict(actor=form, start=start, samples=len(part), scale=scale,
                               error=max(errors), predictedY=sum(r["delta"][1] for r in part),
                               worldXY=math.dist(part[0]["position"][:2], part[-1]["position"][:2])))
            print(report[-1])
            require(max(errors) < .002, "Runtime translation differs from cached motion")
            if "yaw" in part[0]:
                report[-1]["trajectory"] = trajectory(part,keys,.75 if cold else scale)
    return dict(movement=report, hits=events(data, changed))


def trial(args, capture):
    args.project = "HorseProject"
    if not args.offline:
        root = OUT / "animation-history" / uuid4().hex
        data = root / "Data"
        data.mkdir(parents=True)
        writer = AnimationWriter(data, root / "edit", args.project)
        capture(args, "animation-edit", animation=writer)
        require(writer.revision == 1, "Missing animation save")
    edit = analyze("animation-edit", False)
    if not args.offline:
        restored = AnimationWriter(data, root / "cold", args.project)
        require(restored.loose and restored.hash == writer.hash, "Saved animation revision missing")
        capture(args, "animation-cold", animation=restored, cold=True)
    cold = analyze("animation-cold", True)
    if not args.offline:
        clip = next(i for i,c in enumerate(restored.clips) if c["Name"] == "Attack2")
        restored.save(ANIM_REQUEST.pack(2, 0, clip, FIELDS.index("EventCache"), 3, .566667, .9))
        modified = AnimationWriter(data, root / "event", args.project)
        capture(args, "animation-event", animation=modified, cold=True)
    event = analyze("animation-event", True, True)
    (OUT / "animation-report.json").write_text(json.dumps(dict(edit=edit, cold=cold, event=event), indent=2))
