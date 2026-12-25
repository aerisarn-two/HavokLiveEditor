"""Independent pose, clock, notification and extracted-motion trials in temporary Data."""
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
from uuid import uuid4

import numpy as np

from animation_write import AnimationWriter
from hkx_reload import Reload, poses
from preview import OUT
from speed_write import digest, helper
from verify import require


def inventory():
    """Resolve and decode a representative asset without launching Skyrim."""
    from idle_probe import builds
    plan = json.loads((OUT/"projects.json").read_bytes())
    stems = [p["name"] for p in plan["projects"] if p["name"] not in ("DefaultMale","DefaultFemale","FirstPerson")]
    raw = helper("--reload-inventory",request=json.dumps(stems).encode())
    (OUT/"reload-inventory.jsonl").write_bytes(raw)
    projects = {}
    with TemporaryDirectory(dir=OUT) as folder:
        root = Path(folder)
        for project in stems:
            w = AnimationWriter(root/"Data",root/project,project)
            candidates = set(w.events.records)&set(w.events.clips)
            def priority(name):
                shared = any(p!=project for r in w.events.records[name] for p,_ in w.events.users[r["animation"]])
                return shared,"idle" not in name.lower(),"mirror" in name.lower(),len(name),name
            rejected = {}
            for name in sorted(candidates,key=priority):
                try:
                    e = Reload(w,name,root/"work.hkx")
                except RuntimeError as err:
                    rejected[name] = str(err)
                    continue
                projects[project] = dict(clip=name,entry=e.entry,bone=e.bone,tracks=e.info["tracks"],
                                         hash=digest(e.stock),previewOnly=e.shared,rejected=rejected)
                break
            else:
                projects[project] = dict(rejected=rejected)
    report = dict(builds=builds(),projects=projects)
    (OUT/"reload-coverage.json").write_text(json.dumps(report,indent=2))
    require(len(stems)==46 and all("clip" in r for r in projects.values()), "Missing creature coverage")
    print(len(raw.splitlines()),"project/path pairs;",len(projects),"projects decoded;",
          sum(r["previewOnly"] for r in projects.values()),"preview-only selections")


def fixture(editor, kind):
    raw = bytearray(editor.raw)
    if kind=="pose":
        poses(editor.info,raw)[:,editor.marker,2] += 12
    elif kind=="duration":
        struct.pack_into("<f",raw,editor.info["duration"],editor.duration/2)
    elif kind=="motion":
        src = editor.watch.with_name("reference.hkx")
        src.write_bytes(raw)
        helper("--reload-motion-fixture",str(src),str(editor.watch))
        return
    elif kind=="event":
        # Keep the original spline and patch only the annotation word.
        raw = bytearray(editor.stock)
        hit, = [e["source"] for e in editor.record["occurrences"] if e["name"]=="HitFrame"]
        require(hit["Kind"]=="annotation","Wrong event fixture")
        struct.pack_into("<f",raw,hit["Offset"],.9)
    editor.watch.write_bytes(raw)


def verify(data, kind, cold):
    r = data["reload"]
    a,b = r["actors"]
    require(a and b and a!=b and not r["command"][3], "Missing pair or failed update")
    if cold:
        require(not r["changes"] and not any(r["mailbox"]), "Cold override")
    else:
        require(r["mailbox"]==[1,1,1,0] and r["command"][:2]==[3,1] and
                r["saved"]==r["changes"][0]["sha256"], f"Missing save: {r['command']} {r['result']}")
        if kind!="pose":
            require(r["command"][2]==1, "No live update")
    for form in (a,b):
        edited = cold or form==a
        rows = [s for s in r["samples"] if s["actor"]==form and s["draw"]>=25]
        require(len(rows)>=20 and all(s["binding"]==r["entry"]["index"] and s["partial"] and
                s["applied"]==(edited and not cold) for s in rows),f"Sampler scope mismatch: {rows[:2]}")
        result = dict(actor=f"{form:08X}",samples=len(rows),partial=sorted({s["partial"] for s in rows}))
        if kind=="pose":
            z = 116.15+(12 if edited else 0)
            require(all(abs(s["generated"]-z)<1 for s in rows) and
                    sum(abs(s["scene"]-z)<1 for s in rows)>=16, "Wrong deer pose")
            result["sceneZ"] = np.median([s["scene"] for s in rows]).item()
        if kind=="duration":
            duration = float(np.float32(10/3))/(2 if edited else 1)
            dt = np.diff([s["sampled"] for s in rows])
            result["loops"] = int((dt<-duration/2).sum())
            steps = np.where(dt<-duration/2,dt+duration,dt)
            result["elapsed"] = float(np.sum(steps))
            require(result["loops"]>=1 and all(0<=s["sampled"]<=duration for s in rows) and
                    min(steps)>=0 and max(steps)<.2, "Wrong clip clock")
            if form==a:
                elapsed, loops = result["elapsed"], result["loops"]
            else:
                require(abs(result["elapsed"]-elapsed)<.25 and (loops==result["loops"] if cold else
                        loops>result["loops"]), "Wrong elapsed time or loop count")
        if kind=="event":
            clip, = [c for c in data["animation"]["clips"] if c["Name"]=="Attack2"]
            hitCache, = [e for e in clip["Events"] if e["Name"]=="HitFrame"]
            require(abs(hitCache["Time"]-.566667)<.00001,"HKX-only edit changed AnimationData")
            frames = {f["seq"]:f for f in data["animation"]["frames"] if f["clip"]=="Attack2" and
                      f["actor"]==result["actor"]}
            hit, = [frames[t["seq"]] for t in data["tags"] if t["tag"]=="HitFrame" and t["seq"] in frames]
            result["received"] = hit["local"]
            expected = .9 if edited else .566667
            require(-.001<=hit["local"]-expected<.06, "Wrong HitFrame receipt")
            sources = [s["time"] for s in hit["sources"] if s["name"]=="HitFrame"]
            require(len(sources)==2 and all(abs(v-(.9 if cold else .566667))<.00001 for v in sources),
                    "Wrong underlying annotation or restored trigger")
        if kind=="motion":
            seconds = np.diff([s["sampled"] for s in rows])
            delta = np.array([s["motion"][1] for s in rows[1:]])
            speed = delta[seconds>.001]/seconds[seconds>.001]
            result["motionY"] = float(np.median(speed))
            require(abs(result["motionY"]-(8 if edited else 0))<.05, "Wrong extracted Y velocity")
        print(kind,"cold" if cold else "live",result)


def trial(args,capture):
    kind = args.reload_smoke
    args.project = "HorseProject" if kind=="event" else "DeerProject"
    clip = "Attack2" if kind=="event" else "CLIP_Idle_Default"
    args.reload_trial = 2
    root = OUT/"hkx-history"/uuid4().hex
    try:
        compare(args,capture,kind,clip,root)
    finally:
        journal = root/f"reload-{kind}"/"event.json"
        if journal.exists():
            from event_write import restore
            restore(root/"Data",journal)
            require(not any(p.is_file() for p in (root/"Data").rglob("*")),"Residual loose assets")


def compare(args,capture,kind,clip,root):
    for cold in (False,True):
        name = f"reload-{kind}" + ("-cold" if cold else "")
        if not args.offline:
            w = AnimationWriter(root/"Data",root/name,args.project)
            editor = Reload(w,clip,root/"work.hkx")
            if not cold:
                fixture(editor,kind)
                editor.validate(editor.watch.read_bytes())
                original = editor
            else:
                require(digest(editor.stock)==original.saved,"Wrong cold asset")
            capture(args,name,cold=cold,animation=w,reload=editor)
        data = json.loads((OUT/(name+".json")).read_bytes())
        verify(data,kind,cold)


if __name__=="__main__":
    inventory()
