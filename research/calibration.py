"""Cold replay of a previously measured gait. Only writes to a new disposable profile."""
import json
from uuid import uuid4

from preview import OUT
from speed_write import Writer, rollback
from stance_live import analyze, compare, inventory, load
from stride_course import course
from verify import require


def saved_course(project,state,point,rigs,*,repeat=False):
    models,clips = inventory()
    proposal, = [p for p in models[project]["proposals"] if (p["state"],p["point"])==(state,point)]
    suffix = "-repeat" if repeat else ""
    recorded = compare(project,proposal,clips,suffix)
    require(recorded["status"]=="lower measured slip","No confirmed A/B improvement at this pace")
    root = OUT/"calibration"/uuid4().hex
    data = root/"Data"
    data.mkdir(parents=True)
    edit = Writer(data,root/"edit")
    patch = dict(Project=project,State=state,Ordinal=0,Heading=0,Point=point,
                 OldX=proposal["oldX"],Y=proposal["y"],X=proposal["x"])
    edit.commit(patch,["--cache",str(edit.source),"--patch-point"])
    try:
        saved = Writer(data,root/"cold")
        require(saved.hash==edit.hash and saved.loose,"Wrong cold SpeedData")
        batch = f"{project}-{state}-{point}-saved{suffix}"
        course(batch,[project],rigs,proposal,saved=saved)
        name = "stride-"+batch
        capture,rows,_ = load(name)
        actor = next(iter(capture["roster"]))
        require(all("actorEdit" not in r and "revision" not in r for r in rows),"Overlay active in cold trial")
        results,_ = analyze(name,clips)
        checks = [w for w in results[project]["checks"] if w["state"]==state and
                  w["binding"]==proposal["binding"] and abs(w["goal"]/proposal["y"]-1)<.02]
        require(checks,f"No comparable saved window: {results[project]}")
        for w in checks:
            samples = [r for r in rows if r["form"]==actor and w["first"]<=r["seq"]<=w["last"]]
            require(samples and all(abs(r["sampled"]-proposal["x"])<.1 for r in samples),
                    "Saved point did not reach sampler")
        def mean(read):
            return sum(map(read,checks))/len(checks)
        baseline,preview = recorded["stock"],recorded["preview"]
        world,clock = mean(lambda w:w["world"]),mean(lambda w:w["clock"])
        slip = [mean(lambda w:w["cuts"][i]["slip"]) for i in range(3)]
        before,after = proposal["predictedBefore"],proposal["predictedAfter"]
        metrics = dict(trial=name,hash=saved.hash,patch=patch,windows=checks,world=world,clock=clock,
                       stock=baseline["slip"],preview=preview["slip"],saved=slip,prediction=[before,after],
                       residual=[baseline["slip"][1]-before,slip[1]-after])
        (OUT/(name+"-errors.json")).write_text(json.dumps(metrics,indent=2,allow_nan=False)+"\n")
        print({k:v for k,v in metrics.items() if k!="windows"})
        require(all(abs(world/r["world"]-1)<.01 for r in (baseline,preview)) and
                abs(clock/preview["clock"]-1)<.01,"Unmatched pace or clock")
        require(all(a<.99*b for a,b in zip(slip,baseline["slip"])),"Cold result did not repeat measured gain")
    finally:
        rollback(data,edit.history/"1.json")
        require(not edit.path.exists(),"Rollback left loose SpeedData")


if __name__=="__main__":
    # Export an independently accepted window, not a reconstruction of a fit.
    import sys
    pair = json.loads((OUT/"stance-pairs.json").read_text())["DogProject-30-4"+("-repeat" if "--repeat" in sys.argv else "")]
    data,rows,poses = load(pair["stock"]["trial"])
    w = max(pair["stock"]["checks"],key=lambda w:w["cycles"])
    for r in rows:
        if r["form"]!=next(iter(data["roster"])) or not w["first"]<=r["seq"]<=w["last"]:
            continue
        f,p = r["frame"],poses[r["seq"]]
        a,b = f["clips"]
        print(f["graph"],f["step"],f["binding"],p["direct"],r["state"],r["goal"],r["effective"],
              f["parameter"],f["local"],f["dt"],a["knot"],b["knot"],a["playback"],b["playback"],
              *f["position"],*(v for xyz in p["supports"][:4] for v in xyz))
