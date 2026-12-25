"""Measure real root graphs for every project in the stock animation set inventory."""
import argparse
from collections import Counter, defaultdict
import json
import math
import re
import struct
import subprocess
from pathlib import Path

from contact import run
from preview import ACTOR, CONTACT, OUT, REPLAY, ROSTER, sandbox, samples
from projects import PLAN, interpolate
from speed import test_cell
from verify import EXE, check_ledger, observe, require


def select(plan):
    def rank(c):
        name = c["id"] or ""
        return (not re.match(r"^(DLC[12])?Enc", name, re.I),
                bool(re.search("Dead|Template|Test|Dummy", name, re.I)), len(name), name)

    preferred = dict(DefaultFemale="Saadia", DraugrProject="EncDraugr01Template",
                     BoarProject="DLC2EncBoar01", WispProject="EncWispMother",
                     IceWraithProject="EncIceWraith", MudcrabProject="EncMudcrabMedium",
                     WolfProject="EncWolf", DeerProject="EncDeer")
    for p in plan["projects"]:
        name = p["name"]
        if name in ("DefaultMale", "FirstPerson"):
            continue
        candidates = [c for c in plan["candidates"] if c["project"].lower() == name.lower()]
        require(candidates, f"No stock base found for {name}")
        candidate = min(candidates, key=lambda c: (c["id"] != preferred.get(name, ""), rank(c)))
        yield dict(candidate, project=name)


def capture(batch, group, cell="QASmoke"):
    print(batch, [c["id"] for c in group], flush=True)
    with sandbox() as session, test_cell(cell=cell):
        struct.pack_into("<I", session, CONTACT, 6)
        for i, c in enumerate(group):
            local, master = c["form"].split(":")
            ACTOR.pack_into(session, ROSTER + i*ACTOR.size, int(local, 16), master.encode())

        def watch(va, command, pointer):
            if batch == 1:
                camera = re.search(r"Breakpoint (\d+) at ", command(f"break *{va[50796]:#x}"))
                require(camera, "Camera stop unavailable")
                for _ in range(10):
                    response = command("cont", 90)
                    require(f"Stopped on breakpoint {camera[1]} at " in response, response[-600:])
                    if "runCommand" in command("bt"):
                        break
                command(f"delete break {camera[1]}")
                bp = re.search(r"Breakpoint (\d+) at ", command(f"break *{va[13723]:#x}"))
                require(bp, "Placement stop unavailable")
                for _ in range(25):
                    response = command("cont", 90)
                    require(f"Stopped on breakpoint {bp[1]} at " in response, response[-600:])
                    if "spawnCreatures" in command("bt"):
                        print("Verified CreateReferenceAtLocation", hex(va[13723]))
                        break
                else:
                    raise RuntimeError("Missed creature placement")
                command(f"delete break {bp[1]}")
            run(va, command, pointer, session, False)

        observe(check_ledger(), watch, log_name=f"creatures-{batch}.log")
        for i, c in enumerate(group):
            ref, _ = ACTOR.unpack_from(session, ROSTER + i*ACTOR.size)
            c["ref"] = f"{ref:08X}"
        rows = list(samples(session))
        require(len(rows) == struct.unpack_from("<I", session, 8)[0], "Partially published frames")
        data = dict(group=group, rows=rows, cell=cell)
        (OUT / f"creatures-{batch}.json").write_text(json.dumps(data, allow_nan=False))
        print([(c["project"], c["ref"], sum(r["form"] == c["ref"] for r in rows)) for c in group])
        print("Observed:", sorted(set(r["project"] for r in rows)), flush=True)


def measure(project, actor, rows):
    require(rows, f"No updates for {actor}")
    name = project["name"]
    require(all(r["project"] == name for r in rows), f"Wrong graph for {actor}")
    frames = [r["frame"] for r in rows if r["frame"]]
    queries = [r for r in rows if "sampled" in r]
    require(all(r["phase"] == 0 and r["enabled"] and r["effective"] == r["sampled"] for r in queries),
            f"Non-stock query for {name}")
    require(project["output"] or not queries, f"Unexpected sampler in {name}")
    states = Counter(r["state"] for r in queries)
    declared = {e["Key"] for e in project["states"] if e["headings"]}
    misses = [r for r in queries if r["state"] not in declared]
    require(all(r["sampled"] == r["goal"] for r in misses), f"Unexpected fallback for {name}")
    matched = [r for r in queries if r["frame"] and "after" in r["frame"]]
    require(len(matched) == len(queries) and all(r["frame"]["after"] == r["sampled"] for r in matched),
            f"Missing or mismatched graph output: {name}")
    clips = Counter(f["clip"] for f in frames if "clip" in f)
    by_name = defaultdict(list)
    for m in project["motions"]:
        for clip in m["names"]:
            by_name[clip].append(m)
    elapsed = travel = travel3d = 0
    valid = coarse = jumps = 0
    rates = defaultdict(list)
    for a, b in zip(frames, frames[1:]):
        dt = b["dt"]
        if not (a["graph"] == b["graph"] != 0 and a["step"]+1 == b["step"] and 0 < dt <= 0.3):
            continue
        valid += 1
        coarse += dt > 0.05
        elapsed += dt
        step = math.dist(a["position"][:2], b["position"][:2])
        jumps += step > max(128, 1500*dt)
        travel += step
        travel3d += math.dist(a["position"], b["position"])
        clip = b.get("clip")
        if not clip or clip != a.get("clip") or a["binding"] != b["binding"] or len(by_name[clip]) != 1:
            continue
        movement = by_name[clip][0]
        if not 0 <= a["local"] < b["local"] <= movement["duration"]:
            continue
        start, end = [interpolate(movement["xyz"], f["local"], False) for f in (a, b)]
        rates[clip].append((dt, b["local"]-a["local"], math.dist(start, end)))
    clocks = []
    for clip, intervals in rates.items():
        duration, advance, distance = map(sum, zip(*intervals))
        clocks.append(dict(clip=clip, key=by_name[clip][0]["key"], seconds=duration,
                           rate=advance/duration, authoredSpeed=distance/duration))
    require(valid and clips, f"No measurable graph intervals or clips: {name}")
    return dict(name=name, actor=actor, updates=len(frames), intervals=valid, coarse=coarse,
                unpaired=len(rows)-len(frames), seconds=elapsed, horizontal=travel, spatial=travel3d,
                world=travel/elapsed if not jumps else None, jumps=jumps,
                queries=len(queries), nonzero=sum(r["goal"] > 0 for r in queries),
                peakGoal=max((r["goal"] for r in queries), default=None), states=dict(states),
                fallback=len(misses), changed=sum(r["goal"] != r["sampled"] for r in queries),
                readable=len(matched), stored=sum(r["frame"]["after"] == r["sampled"] for r in matched),
                clips=dict(clips), clocks=sorted(clocks, key=lambda x: -x["seconds"]))


def table(plan, report, destination):
    results = {r["name"]: r for r in report}
    lines = ["| Project | Speed input | Blocks | Sweep | Updates | Queries (+goal) | Seconds | XY u/s |",
             "|---|---|---:|---:|---:|---:|---:|---:|"]
    for p in plan["projects"]:
        r = results[p["name"]]
        axis = "none" if not p["output"] else "unresolved" if not p["ladders"] else p["axis"]
        queries = f"{r['queries']} ({r['nonzero']})" if r["queries"] else "—"
        speed = f"{r['world']:.2f}" if r["world"] is not None else "jump"
        lines.append(f"| {r['name']} | {axis} | {len(p['motions'])} | {len(p['queries'])} | "
                     f"{r['updates']} | {queries} | {r['seconds']:.2f} | {speed} |")
    destination.write_text("\n".join(lines) + "\n")


def analyze(plan, actors, batches, destination):
    projects = {p["name"]: p for p in plan["projects"]}
    report, failures = [], []
    trace = OUT / "creature-queries.jsonl"
    with trace.open("w") as stream:
        for batch in batches:
            data = json.loads((OUT / f"creatures-{batch}.json").read_bytes())
            expected = actors[(batch-1)*8:batch*8]
            require([{k: v for k, v in c.items() if k != "ref"} for c in data["group"]] == expected,
                    f"Roster changed in batch {batch}")
            by_form = defaultdict(list)
            for seq, row in enumerate(data["rows"]):
                require(row["seq"] == seq, f"Gap in batch {batch}")
                by_form[row["form"]].append(row)
                if "sampled" in row:
                    stream.write(json.dumps(row, allow_nan=False) + "\n")
            group = data["group"]
            if batch == 1:
                group += [dict(project=p, ref="00000014", id="Player") for p in ("DefaultMale", "FirstPerson")]
            for c in group:
                name = c["project"]
                rows = [r for r in by_form[c["ref"]] if r["project"] == name]
                try:
                    require(c["ref"] != "00000000", f"Placement failed for {name}")
                    result = measure(projects[name], c, rows)
                except RuntimeError as err:
                    failures.append(str(err))
                    continue
                report.append(result)
                speed = f"{result['world']:.2f}" if result["world"] is not None else "jump"
                print(f"{name:30} {result['updates']:4} frames  {result['nonzero']:4}/{result['queries']:4} positive"
                      f"  {speed:>7} u/s  {result['stored']}/{result['readable']} stored")
    subprocess.run(["dotnet", str(REPLAY), str(EXE.parent / "Data"), str(trace)], check=True)
    suffix = "" if len(batches) == math.ceil(len(actors)/8) else "-partial"
    (OUT / f"creature-report{suffix}.json").write_text(json.dumps(dict(projects=report, failures=failures),
                                                               indent=2, allow_nan=False))
    print(len(report), "projects", {key: sum(r[key] for r in report) for key in
          ("updates", "queries", "nonzero", "changed", "fallback", "readable", "stored", "unpaired")})
    require(not failures, str(failures))
    if not suffix:
        require({r["name"] for r in report} == set(projects), "Missing project")
        table(plan, report, destination)


def controls(plan, actors, offline):
    by_name = {c["project"]: c for c in actors}
    targets = ["ChickenProject", "DogProject", "BearProject"]
    if not offline:
        capture("inn", [dict(by_name[n]) for n in targets], "WhiterunBanneredMare")
        capture("water", [], "PurewaterRun01")
    inn = json.loads((OUT / "creatures-inn.json").read_bytes())
    water = json.loads((OUT / "creatures-water.json").read_bytes())
    walk = [json.loads(line) for line in (OUT / "contact-74.jsonl").read_text().splitlines()]
    selected = defaultdict(list)
    for row in walk:
        if row["phase"] == 0 and row["player"]:
            selected[row["project"]].append(row)
    for actor in inn["group"]:
        require(actor["project"] in targets and actor["form"] == by_name[actor["project"]]["form"],
                f"Unexpected inn reference: {actor}")
        selected[actor["project"]].extend(r for r in inn["rows"] if r["form"] == actor["ref"])
    for row in water["rows"]:
        if row["project"] == "SlaughterfishProject":
            selected[row["project"]].append(row)
    trace = OUT / "creature-controls.jsonl"
    summary = {}
    with trace.open("w") as stream:
        for name in targets + ["DefaultMale", "FirstPerson", "SlaughterfishProject"]:
            rows = [r for r in selected[name] if "sampled" in r]
            require(rows and all(r["project"] == name and r["enabled"] and r["phase"] == 0 and
                    r["frame"] and r["frame"].get("after") == r["effective"] == r["sampled"] for r in rows),
                    f"Missing or mismatched {name} control")
            for row in rows:
                stream.write(json.dumps(row, allow_nan=False) + "\n")
            summary[name] = dict(queries=len(rows), positive=sum(r["goal"] > 0 for r in rows),
                                 peakGoal=max(r["goal"] for r in rows),
                                 forms=sorted({r["form"] for r in rows}))
            print(name, summary[name])
    subprocess.run(["dotnet", str(REPLAY), str(EXE.parent / "Data"), str(trace)], check=True)
    (OUT / "creature-controls.json").write_text(json.dumps(summary, indent=2))
    main = json.loads((OUT / "creature-report.json").read_bytes())
    require(not main["failures"], "Resolve the primary batch failures before checking coverage")
    positive = {r["name"] for r in main["projects"] if r["nonzero"]}
    positive.update(name for name, result in summary.items() if result["positive"])
    expected = {p["name"] for p in plan["projects"] if p["output"]}
    require(positive == expected, f"Positive-goal coverage differs for {sorted(positive ^ expected)}")
    print(f"Positive gameplay queries for every sampler project ({len(positive)}/{len(expected)})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", type=int, action="append")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--controls", action="store_true", help="inn, aquatic and stock player follow-up")
    parser.add_argument("--table", type=Path, default=OUT / "creature-table.md",
                        help="Markdown table destination for a complete run")
    args = parser.parse_args()
    plan = json.loads(PLAN.read_bytes())
    actors = list(select(plan))
    if args.controls:
        require(not args.batch, "Choose either a batch or controls")
        controls(plan, actors, args.offline)
        raise SystemExit(0)
    batches = sorted(set(args.batch or range(1, math.ceil(len(actors)/8)+1)))
    require(all(0 < batch <= math.ceil(len(actors)/8) for batch in batches), "Invalid batch")
    if not args.offline:
        for batch in batches:
            capture(batch, [dict(a) for a in actors[(batch-1)*8:batch*8]])
    analyze(plan, actors, batches, args.table)
