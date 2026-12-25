"""Verify the actor overlay against 49177 and the fresh process against the saved digit."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from animation_write import AnimationWriter
from combat_probe import EVENT
from preview import OUT
from set_inspector import SetSource, target, verify_trial
from speed_write import helper, rollback
from verify import require


def verify(name, cold):
    verify_trial(name, "moving" if cold else "stock", editing=not cold)
    data = json.loads((OUT/(name+".json")).read_bytes())
    m = data["sets"]
    require(m["status"]==(0 if cold else 3), "Expected a completed shared save only in the first run")
    actor, *others = [int(k,16) for k,v in data["roster"].items() if v["project"]=="HorseProject"]
    ai = [r for r in m["observed"] if r[0]=="ai" and int(r[1])==actor]
    # Attribute samples at the preceding key lookup, even if a later build
    # reuses the same address for another actor.
    owners, trace = {}, []
    for r in m["combat"]:
        if r["stop"]=="key":
            owners[r["context"]] = r["actor"]
        if r["stop"] in ("key","sample","store") and owners.get(r["context"])==actor:
            trace.append(r)
    keys = [r for r in trace if r["stop"]=="key"]
    samples = [r for r in trace if r["stop"]=="sample" and r["event"]==EVENT]
    stores = [r for r in trace if r["stop"]=="store" and r["event"]==EVENT]
    require(len(keys)==len(ai) and len(samples)==len(stores)==sum(int(r[6])//2 for r in ai),
            "Missing native or debugger observations")
    phases = {}
    for r,key in zip(ai,keys):
        serial,forced = map(int,r[9:])
        require(key["newKey"]==0 and abs(key["draw"]-int(r[2]))<=1 and r[3:5]==["0","0"],
                "Actor, hands or owner changed")
        moving = cold or serial in (1,3)
        require(abs(float(r[8])-(1.112678 if moving else 126.81317))<.0001, "Stale maximum reach")
        if serial not in phases:
            require(r[6]=="2" and key["key"]==0xffffffff and (cold or not serial or forced or int(r[5])),
                    "No AI resampling at transition")
            phases[serial] = (key["draw"],key["context"],forced)
    require(list(phases)==([0] if cold else [0,1,2,3]), f"Incomplete A/B/undo/redo: {phases}")
    if not cold:
        require(any(s and f and ctx==phases[s-1][1] for s,(_,ctx,f) in phases.items()),
                "No forced resample of an existing context")
    canonical = {r["array"] for r in keys if r["array"]}
    require(len(canonical)==1, "Private array escaped the refresh call")
    if not cold:
        peer, = others
        bystander = [r for r in m["observed"] if r[0]=="ai" and int(r[1])==peer]
        peer_keys = [r for r in m["combat"] if r["stop"]=="key" and r["actor"]==peer]
        require(len(peer_keys)==len(bystander) and {r["array"] for r in peer_keys if r["array"]}==canonical and
                any(phases[1][0]<=int(r[2])<phases[2][0] or int(r[2])>=phases[3][0] for r in bystander) and
                not any(r["stop"]=="speed" and r["actor"]==peer for r in m["combat"]) and
                all(r[9:]==["0","0"] and abs(float(r[8])-126.81317)<.0001 for r in bystander),
                "Missing stock bystander while previewing")
        print("Shared-array control",hex(peer),len(bystander),"stock predictions")
    for sample,store,p in zip(samples,stores,(r for r in ai if int(r[6]))):
        moving = cold or int(p[9]) in (1,3)
        require(sample["moving"]==moving and sample["clip"]=="Attack2" and
                (sample["array"] not in canonical)==(moving and not cold) and
                abs(store["reach"]-(-1 if moving else 126.81317))<.0001 and
                abs(store["time"]-.566667)<.00001, "Unexpected engine sample or reach")
    unchanged = [r for r in trace if r["stop"]=="store" and r["event"]=="attackStart_Attack1"]
    require(len(unchanged)==len(stores) and all(abs(r["reach"]-1.112678)<.0001 and
            abs(r["time"]-.866667)<.00001 for r in unchanged) and
            all(not r["moving"] for r in trace if r["stop"]=="sample" and r["event"]!=EVENT),
            "Other attack changed")
    speed = [r for r in m["combat"] if r["stop"]=="speed" and r["actor"]==actor]
    require(speed and all(r["event"]==EVENT and r["reach"]==-1 for r in speed), "Missing attacker speed path")
    print(name,"phase / draw / forced",[(s,d,f) for s,(d,_,f) in phases.items()],"speed checks",len(speed))


def trial(args,capture):
    if not args.offline:
        with TemporaryDirectory(dir=OUT) as tmp:
            root = Path(tmp)
            data = root/"Data"
            source = SetSource(data,root/"edit")
            animation = AnimationWriter(data,root/"anim",args.project)
            try:
                capture(args,"set-edit",animation=animation,sets=source)
                require(source.revision==1 and target(data).read_bytes()==helper("--set-fixture","moving"),
                        "No exact single-entry save")
                restored = SetSource(data,root/"reload")
                require(restored.loose and restored.hash==source.hash,"Wrong reopened SetData")
                capture(args,"set-cold",cold=True,animation=animation,sets=restored)
            finally:
                if source.revision:
                    rollback(data,source.history/"1.json",resolve=target,archive=source.archive)
                require(not target(data).exists(),"Expected archive-only Data after rollback")
    verify("set-edit",False)
    verify("set-cold",True)
    require(json.loads((OUT/"set-edit.json").read_bytes())["sets"]["saved"] ==
            json.loads((OUT/"set-cold.json").read_bytes())["sets"]["sha256"],"Different saved and loaded revisions")
