"""Live isolated behavior revisions in the HLE two-actor sandbox, AE 1.7.104."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import itertools
import json
import math
import os
from pathlib import Path
import re
import shutil
import statistics
import struct
import subprocess
import sys
import tempfile
import threading

import actors
import contact
from animation_write import AnimationWriter
from event_write import archive, digest, physical, overrides
from graph_trace import Graph, check_capture, project_index, sources, variables
from preview import (CAPACITY, CONTACT, EVENT, EVENTS, GAME, GRAPH, GRAPH_FRAME, GRAPH_NODE,
                     GRAPH_STRIDE, MARKER, MOTION, OUT, POSE, REPLAY, RIGS, STRIDE, SUPPORT,
                     SUPPORTS, TRIAL)
from speed_write import target
from verify import EXE, require


def clip(graph,name):
    node,=[n for n in graph["nodes"] if n["type"]=="hkbClipGenerator" and n["name"]==name]
    slot,=node["details"]["binding"]["slots"]
    return slot


def hit_time(graph,name):
    node,=[n for n in graph["nodes"] if n["type"]=="hkbClipGenerator" and n["name"]==name]
    hits=[t for t in node["details"]["triggers"] or [] if t["id"]>=0 and
          graph["events"][t["id"]].casefold()=="hitframe"]
    if not hits: return None
    require(len(hits)==1 and not hits[0]["relative"] and hits[0]["time"]>0,
            "Expected one absolute HitFrame")
    return hits[0]["time"]


def contract(graph,rest,action,event,state=None):
    require(len(graph["variables"])<=256 and graph["events"].count(event)==1,"Bad graph input")
    for symbols in (graph["events"],[v["name"] for v in graph["variables"]],[v["name"] for v in graph["properties"]]):
        require(len(set(s.casefold() for s in symbols))==len(symbols),"Ambiguous symbol")
    require([v["type"] for v in graph["variables"] if v["name"]=="Speed"]==[4],"Missing REAL Speed")
    require(all(v["type"]==0 for v in graph["variables"] if v["name"]=="bIsSynced"),"Invalid sync flag")
    require(not any(n["type"]=="hkbBehaviorReferenceGenerator" for n in graph["nodes"]),"Referenced graph")
    if state is None: return clip(graph,rest),clip(graph,action)
    machine,=[n for n in graph["nodes"] if n["type"]=="hkbStateMachine" and n["name"]==rest]
    choice,=[s for s in machine["details"]["states"] if s["id"]==state and s["enabled"]]
    require(machine["offset"]!=graph["root"],"Use a stable inner machine or rest clip")
    return (choice["id"],choice["name"]),clip(graph,action)


def local_types(base,declarations):
    from graph_sync import CHANNELS, PREPARE
    reserved={s.casefold() for s in (*CHANNELS,*PREPARE,*base["events"],"bIsSynced",
              *(v["name"] for key in ("variables","properties") for v in base[key]))}
    allowed={}
    require(len(declarations)<=32,"Too many local variables")
    for spec in declarations:
        name,_,kind=spec.partition(":")
        require(re.fullmatch(r"[a-z]{2,12}[A-Z][A-Za-z0-9_]*",name) and len(name)<=63 and
                name.casefold() not in reserved and kind in ("bool","real"),"Invalid local variable: "+spec)
        allowed[name]=0 if kind=="bool" else 4
        reserved.add(name.casefold())
    return allowed


def variable_bindings(g):
    links=Counter()
    for n in g["nodes"]:
        name="<root>" if n["offset"]==g["root"] else n["name"]
        def link(member,i):
            require(0<=i<len(g["variables"]),"Unresolved live binding")
            links[n["type"],name,member,g["variables"][i]["name"]]+=1
        for b in n["bindings"] or []:
            if b["kind"]==0: link(b["member"],b["variable"])
        if n["type"]=="hkbStateMachine" and (i:=n["details"]["syncVariable"])!=-1:
            link("<sync>",i)
    return links


def check_symbols(base,candidate,allowed=None):
    for key in ("events","eventFlags","properties"):
        require(base[key]==candidate[key],"Incompatible graph symbols: changed "+key)
    old,new=base["variables"],candidate["variables"]
    if allowed:
        extras=[v for v in new if v["name"] in allowed]
        require(len(new)<=256 and len({v["name"].casefold() for v in new})==len(new) and
                all(v["type"]==allowed[v["name"]] and not v["role"] and not v["flags"] for v in extras)
                and [v for v in new if v["name"] not in allowed]==old,"Incompatible graph symbols: local schema")
        before,after=variable_bindings(base),variable_bindings(candidate)
        require(before<=after and all(k[3] in allowed and k[2]!="<sync>" for k in after-before),
                "Changed existing binding or synchronization")
        return
    if old==new: return
    before={v["name"]:i for i,v in enumerate(old)}
    after={v["name"]:i for i,v in enumerate(new)}
    changes=[]
    for name,i in after.items():
        if name not in before: changes.append(f"+{name}@{i}")
        elif old[before[name]]!=new[i]: changes.append(f"changed {name}@{i}")
    changes.extend(f"-{name}@{i}" for name,i in before.items() if name not in after)
    moved=[f"{name} {i}->{after[name]}" for name,i in before.items()
           if name in after and after[name]!=i]
    raise RuntimeError(f"Incompatible graph symbols: variables {len(old)}->{len(new)}, "
                       f"{len(moved)} shifted; "+", ".join(changes[:6]+moved[:3]))


def compatible(stock,new,allowed=None):
    a,b=stock["graphs"][0],new["graphs"][0]
    require(len(new["graphs"])==len(stock["graphs"])==1 and not new["references"],"Unexpected owner")
    require(stock["rig"]==new["rig"] and stock["hashes"][stock["rig"]]==new["hashes"][new["rig"]]
            and stock["slots"]==new["slots"] and all(s["available"] for s in new["slots"]),"Changed rig/slots")
    check_symbols(a,b,allowed)
    def clips(g):
        return sorted((n["name"],n["details"]["asset"],n["details"]["binding"]["slots"])
                      for n in g["nodes"] if n["type"]=="hkbClipGenerator")
    require(clips(a)==clips(b),"Changed clip bindings")


class Live(Graph):
    def __init__(self,animation,options,work):
        super().__init__(animation,None)
        self.options,self.work=options,work
        self.clock=False
        self.base=dict(form=options.actor,project=self.project)
        self.revisions=[]
        self.allowed=local_types(self.files[0],options.local)
        self.bindings=contract(self.files[0],options.rest,options.clip,options.event,options.state)
        self.trigger=hit_time(self.files[0],options.clip)
        require(len(self.files)==1 and self.project.casefold() not in ("defaultmale","defaultfemale","firstperson"),
                "Expected one creature behavior")
        self.source=target(options.data)
        if not self.source.exists(): self.source=None
        self.dll=options.dll or OUT/"native/HavokLiveEditor.dll"

    def stage(self,session):
        super().stage(session)
        struct.pack_into("<I",session,GRAPH,20)
        opt=self.options
        if opt.bone:
            struct.pack_into("<32s",session,RIGS,self.project.encode())
            for i,bone in enumerate(opt.bone):
                MARKER.pack_into(session,RIGS+32+i*MARKER.size,bone.encode(),b"",0,0,0)
        project=self.manifest["project"].removeprefix("meshes/").replace("/","\\")
        rest=self.bindings[0] if opt.state is None else opt.state
        (GAME/"hle-live.txt").write_text(f"{project}\n{opt.rest}\n{opt.event}\n"
            f"{rest} {len(opt.revision)} {opt.span} {int(opt.state is not None)}\n"+
            "".join(f"{name} {kind}\n" for name,kind in self.allowed.items()))
        dll=GAME/"Data/SKSE/Plugins/HavokLiveEditor.dll"
        if opt.dll:
            require(dll.is_symlink(),"Expected sandbox DLL link")
            dll.unlink()
            dll.symlink_to(self.dll.resolve(strict=True))
        data=GAME/"Data"
        for plugin in opt.plugin:
            dest=data/plugin.name
            require(plugin.suffix.lower() in (".esp",".esm",".esl") and not dest.exists() and
                    not dest.is_symlink() and not any(c in plugin.name for c in "\r\n"),"Plugin collision")
            shutil.copyfile(plugin,dest)
            with (GAME/"Skyrim.ccc").open("ab") as out:
                out.write(("\r\n"+plugin.name+"\r\n").encode())
        base=json.loads(subprocess.check_output(["dotnet",opt.replay,data,"--graph-actor",opt.actor,
                                                 *(p.name for p in opt.plugin)]))
        require(base["projectPath"]==self.manifest["project"],"Actor race uses another project")
        self.base=base
        for src in opt.data.rglob("*"):
            if not src.is_file() or src.suffix.lower() not in (".nif",".txt"): continue
            key=src.relative_to(opt.data).as_posix().lower()
            if not key.startswith("meshes/") or key=="meshes/animationdatasinglefile.txt": continue
            if not (key.endswith(".nif") or key=="meshes/animationsetdatasinglefile.txt"): continue
            dest=data/key
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open("xb") as out: out.write(src.read_bytes())
        self.stock=project_index(self.manifest["project"],overrides(data))
        require(self.stock["graphs"][0]["hash"]==self.files[0]["hash"],"Stale staged behavior")
        for key in ("project","character","entry"):
            path=self.manifest[key]
            src=physical(data,path)
            raw=src.read_bytes() if src.exists() else archive(path)
            require(digest(raw)==self.manifest["hashes"][path],"Stale "+key)
            (self.work/(key+".hkx")).write_bytes(raw)
        self.hashes={p.name:digest(p.read_bytes()) for p in
                     (dll,opt.replay,opt.replay.with_name("HKSK.dll"),*opt.plugin)}
        self.hashes["indexReplay"]=digest(REPLAY.read_bytes())

    def publish(self,index,request,measurement):
        opt=self.options
        stem=f"hlelive{index}"
        path=self.work/stem
        path.mkdir()
        source=self.work/"entry.hkx"
        if request.lower().endswith(".hkx"):
            source=Path(request)
            rate="0"
        elif request=="probe":
            rate=request
        elif request.startswith("hit:"):
            target=int(request[4:])
            require(self.trigger and measurement.get("hitStep") and target>0,"Missing live HitFrame")
            # Start from the measured clock and time to contact, with a
            # half-step margin so the first crossing is on the requested step.
            rate=measurement["rate"]*measurement["hitStep"]/(target-.5)
            require(.5<=rate<=2,"Target outside playback range")
            rate=str(rate)
        else:
            require(.5<=float(request)<=2,"Invalid playback")
            rate=request
        snapshot=path/"candidate.hkx"
        shutil.copyfile(source,snapshot)
        result=subprocess.check_output(["dotnet",opt.replay,EXE.parent/"Data","--live-graph",
            self.work/"project.hkx",self.work/"character.hkx",snapshot,path,stem,opt.clip,rate])
        prefix=self.manifest["project"].rsplit("/",1)[0]+"/"
        project=prefix+stem+"project.hkx"
        assets={project:path/(stem+"project.hkx"),prefix+"characters/"+stem+".hkx":path/(stem+".hkx"),
                prefix+"behaviors/"+stem+"behavior.hkx":path/(stem+"behavior.hkx")}
        loose=overrides(GAME/"Data")
        require(not assets.keys() & loose.keys(),"Revision already linked")
        new=project_index(project,loose|{k:str(v) for k,v in assets.items()})
        compatible(self.stock,new,self.allowed)
        graph,=new["graphs"]
        require(contract(graph,opt.rest,opt.clip,opt.event,opt.state)==self.bindings and
                next(n for n in graph["nodes"] if n["offset"]==graph["root"])["name"]==stem+"Root",
                "Private owner mismatch")
        for key,src in assets.items():
            dest=physical(GAME/"Data",key)
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open("xb") as out: out.write(src.read_bytes())
            require(digest(dest.read_bytes())==new["hashes"][key],"Changed revision")
        self.write_index(path,files=[graph])
        self.files.append(graph)
        self.revisions.append(dict(request=request,source=digest(snapshot.read_bytes()),rate=float(result),measurement=measurement,
                                   hashes=new["hashes"]))
        (path/"hle-graph.bin").rename(GAME/(stem+".bin"))
        print("Published",stem,graph["hash"],flush=True)

    def control(self,va,command,pointer,session):
        stop=threading.Event()
        def watch():
            # Consume only published graph frames. Wait for A's measured
            # baseline (or restore) before opening the next candidate file.
            slot=0
            last=None
            seen=set()
            clocks={}
            receipts={}
            event=0
            with (self.work/"live.jsonl").open("x") as log:
                while not stop.wait(.02):
                    actor=struct.unpack_from("<I",session,actors.ROSTER)[0]
                    while event<512:
                        ready,seq,tag=EVENT.unpack_from(session,EVENTS+event*EVENT.size)
                        if not ready: break
                        event+=1
                        if tag.partition(b"\0")[0].lower()==b"hitframe": receipts[seq]=True
                    while slot<CAPACITY:
                        pos=GRAPH+16+slot*GRAPH_STRIDE
                        ready,form,g,step,draw,owner,count,words,lost=GRAPH_FRAME.unpack_from(session,pos)
                        if not ready:
                            # Non-project actors can reserve intervening motion slots.
                            if struct.unpack_from("<I",session,MOTION+8+slot*STRIDE)[0] and form==0:
                                slot+=1
                                continue
                            break
                        slot+=1
                        if form!=actor: continue
                        nodes=[GRAPH_NODE.unpack_from(session,pos+GRAPH_FRAME.size+j*GRAPH_NODE.size)
                               for j in range(count)]
                        clips=[n[6] for n in nodes if n[4]==2]
                        if (g,clips)!=last:
                            print(json.dumps(dict(draw=draw,graph=g,owner=owner,clips=clips)),file=log,flush=True)
                            last=g,clips
                        if owner==1 and g not in seen:
                            for n in nodes:
                                if (n[4]==2 and n[6]==self.bindings[1] and n[0] and
                                    self.files[0]["nodes"][n[0]-1]["name"]==self.options.clip):
                                    clocks.setdefault(g,[]).append((slot-1,step,n[7]))
                    for g,rows in clocks.items():
                        if g in seen or len(rows)<5: continue
                        hits=[s-rows[0][1]+1 for seq,s,t in rows if seq in receipts]
                        if self.trigger and not hits: continue
                        require(len(hits)<=1,"Duplicate live HitFrame")
                        rate=60*statistics.median(y[2]-x[2] for x,y in zip(rows,rows[1:]))
                        result=dict(graph=g,rate=round(rate,5),hitStep=hits[0] if hits else None)
                        if self.options.bone:
                            seq=rows[hits[0]-1 if hits else 0][0]
                            if not POSE.unpack_from(session,CONTACT+TRIAL.size+seq*POSE.size)[0]: continue
                            mask,_,*xyz=SUPPORT.unpack_from(session,SUPPORTS+seq*SUPPORT.size)
                            require(mask==(1<<len(self.options.bone))-1,
                                    "Unresolved live markers: "+str([b for i,b in enumerate(self.options.bone)
                                                                    if not mask & (1<<i)]))
                            result["world"]={b:xyz[3*i:3*i+3] for i,b in enumerate(self.options.bone)}
                        print(json.dumps(result),file=log,flush=True)
                        seen.add(g)
                        if len(seen)<=len(self.options.revision):
                            self.publish(len(seen),self.options.revision[len(seen)-1],result)
        with ThreadPoolExecutor(1) as pool:
            future=pool.submit(watch)
            try:
                contact.run(va,command,pointer,session,False)
            finally:
                stop.set()
                future.result()

    def decode(self,session):
        debug=super().decode(session)
        debug["builds"].update(self.hashes)
        debug.update(revisions=self.revisions,input=self.options.event,clip=self.options.clip,
                     local=self.options.local,
                     expected=len(self.options.revision),rest=self.options.rest,restState=self.options.state,
                     markers=self.options.bone)
        return debug


def check_local_links(trace,actor,frames):
    """Audit the active manager just before each action, including the peer."""
    from graph_sync import CHANNELS
    signals=[s for s in trace["signals"] if s["actor"]==actor]
    headers=[s for s in signals if s["kind"]=="auditHeader"]
    inputs=[s for s in signals if s["kind"]=="event" and s["name"]==trace["input"] and s["before"]!=s["after"]]
    require(len(headers)==len(inputs)==2*trace["expected"]+1,"Missing live variable audit")
    counts=[]
    for header,event in zip(headers,inputs):
        draw,owner=header["draw"],header["owner"]
        graph=trace["files"][owner-1]
        table=graph["variables"]
        ids={v["name"].casefold():i for i,v in enumerate(table)}
        require(header["before"]==1 and header["after"]==len(table) and header["order"]<event["order"] and
                0<=event["draw"]-draw<=5 and owner==event["owner"] and
                any(f["owner"]==owner and abs(f["draw"]-draw)<=1 for f in frames),"Stale live manager")
        def rows(kind):
            return [s for s in signals if s["kind"]==kind and s["draw"]==draw and s["owner"]==owner
                    and s["clone"]==header["clone"]]
        links=sorted(rows("variableLink"),key=lambda r:r["key"])
        require(len(links)==len(table) and all(
            r["name"].casefold()==v["name"].casefold() and r["key"]==r["after"]==i and
            (r["before"],r["phase"],r["weight"])==(v["type"],v["role"],v["flags"])
            for i,(r,v) in enumerate(zip(links,table))),"Misdirected variable word")
        events=sorted(rows("eventLink"),key=lambda r:r["key"])
        require(len(events)==len(graph["events"])==header["phase"] and all(
            r["key"]==i and r["after"]==1 and r["before"]==graph["eventFlags"][i] and
            r["name"].casefold()==graph["events"][i].casefold() for i,r in enumerate(events)),
            "Changed event lookup")
        reads=rows("actorRead")
        require(sorted(r["key"] for r in reads)==[i for i,v in enumerate(table) if v["type"] in (0,3,4)]
                and all(r["weight"]==1 and r["key"]==ids[r["name"].casefold()] and
                        r["phase"]==table[r["key"]]["type"] and
                        r["after"]==(bool(r["before"]) if r["phase"]==0 else r["before"]) for r in reads),
                "Wrong live actor getter")
        xyz=rows("vectorRead")
        require([(r["key"],r["phase"]) for r in xyz]==[(i,axis) for i,v in enumerate(table)
                if v["type"]==7 for axis in range(3)] and all(
                r["weight"]==1 and r["key"]==ids[r["name"].casefold()] and r["before"]==r["after"]
                for r in xyz),"Wrong vector lookup")
        def cache(kind):
            entries=rows(kind)
            result={r["name"].casefold():r["key"] for r in entries}
            require(len(result)==len(entries) and all(i==ids.get(k,-1) for k,i in result.items()),
                    "Stale live variable cache")
            return result
        initial,final=cache("cacheLink"),cache("cacheAfter")
        require(len(initial)==header["key"] and initial.items()<=final.items() and final,
            "Stale live variable cache")
        channels=rows("channelLink")
        expected={k.casefold():v[0] for k,v in CHANNELS.items() if k.casefold() in ids}
        require(len(channels)==len(expected)==header["weight"] and all(
            not r["before"] and r["weight"]==1 and r["phase"]==ids[r["name"].casefold()] and
            r["key"]==expected[r["name"].casefold()]
            for r in channels) and {r["name"].casefold() for r in channels}==set(expected),
            "Misdirected channel")
        counts.append(len(links))
    return counts


def verify_pair(data,*,resets=()):
    """Validate shared isolation and swap evidence before testing the exercise."""
    trace=data["debug"]
    check_capture(trace)
    a,b=trace["actors"]
    count=trace["expected"]
    require(a!=b and len(trace["files"])==count+1 and len(trace["revisions"])==count,
            "Missing actor or revision: "+str(trace["signals"][-2:]))
    changes=[s for s in trace["signals"] if s["kind"]=="revision"]
    require([(r["actor"],r["key"],r["before"],r["after"],r["owner"]) for r in changes]==
            [(a,key,1,attached,owner) for i in range(count) for key,attached,owner in
             [(200,0,1),(270,1,i+2),(500,1,1)]],f"Unexpected swap receipts: {changes}")
    base,*private=trace["files"]
    allowed=local_types(base,trace.get("local",[]))
    for spec,file in zip(trace["revisions"],private):
        require(spec["hashes"].get(file["path"])==file["hash"],"Different private behavior")
        check_symbols(base,file,allowed)
    poses={p["seq"]:p for p in data["poses"]}
    markers=trace.get("markers",[])
    pair={}
    for actor in (a,b):
        frames=[f for f in trace["frames"] if f["actor"]==actor]
        require(all(y["draw"]==x["draw"]+1 for x,y in zip(frames,frames[1:])),"Discontinuous draws")
        if markers:
            world=[(f["draw"],poses[f["seq"]]["supports"]) for f in frames if f["draw"]>=40 and f["seq"] in poses]
            require(not any(all(math.dist(x[i],y[i])>50 for i in range(len(markers))) and
                            not (actor==a and any(start<=t<=end+1 for t in resets))
                            for (start,x),(end,y) in zip(world,world[1:])),"World discontinuity in stationary trial")
        gens=[(g,list(rows)) for g,rows in itertools.groupby(frames,key=lambda f:f["graph"])]
        expected=[1]+[x for i in range(count) for x in (i+2,1)] if actor==a else [1]
        require(len(gens)==len(expected)==len({g for g,_ in gens}),"Unexpected generation count")
        require([s["key"] for s in trace["signals"] if s["actor"]==actor and s["kind"]=="retirement"]==
                [g for g,_ in gens[:-1]],"Missing retirement")
        for (_,rows),owner in zip(gens,expected):
            require(all(f["owner"]==owner and not f["omitted"] and
                        f["words"] and len(f["words"])==len(trace["files"][owner-1]["variables"]) for f in rows),
                    "Incomplete generation")
            require(all(y["step"]==x["step"]+1 for x,y in zip(rows,rows[1:])),"Lost graph update")
            # The next update publishes the previous scene pose. Never
            # bridge a retirement with the incoming generation's bones.
            if markers:
                require(all(f["seq"] in poses and poses[f["seq"]]["direct"]==(1<<len(markers))-1
                            for f in rows[:-1]),"Missing world marker")
            if owner>1 and trace["revisions"][owner-2]["request"]=="probe":
                probe=[variables(trace,f) for f in rows]
                graph=trace["files"][owner-1]
                require(("hkbClipGenerator",trace["clip"],"playbackSpeed","hleProbeRate") in variable_bindings(graph)
                        and trace["revisions"][owner-2]["rate"]==1.25 and len(probe)>10 and
                        all(v["hleProbeFast"] and v["hleProbeRate"]==1.25 for v in probe[5:]),
                        "Local playback probe inactive")
        if actor==a:
            for i,revision in enumerate(trace["revisions"]):
                discard,install,restore=changes[3*i:3*i+3]
                prior,trial,after=gens[2*i:2*i+3]
                require(prior[1][0]["draw"]<=discard["draw"]<install["draw"]<restore["draw"] and
                        0<=trial[1][0]["draw"]-install["draw"]<=1 and
                        0<=after[1][0]["draw"]-restore["draw"]<=1,"Unmatched swap boundary")
                if "measurement" in revision:
                    require(revision["measurement"]["graph"]==prior[0],"Stale measurement")
        pair[actor]=gens
    return pair


def verify(data):
    pair=verify_pair(data)
    trace=data["debug"]
    a,b=trace["actors"]
    count=trace["expected"]
    index=sources(trace)
    receipts=[tag["seq"] for tag in data["tags"] if tag["tag"].casefold()=="hitframe"]
    poses={p["seq"]:p for p in data["poses"]}
    markers=trace.get("markers",[])
    used=[]
    measures={}
    for actor,gens in pair.items():
        frames=[f for _,rows in gens for f in rows]
        samples=[(f,n["time"]) for f in frames for n in f["nodes"] if n["kind"]==2 and n["source"] and
                 index[n["source"]][1]["name"]==trace["clip"]]
        spans=[list(rows) for _,rows in itertools.groupby(enumerate(samples),
                key=lambda p:(p[1][0]["graph"],p[1][0]["step"]-p[0]))]
        rates,contacts,motion=[],[],[]
        inputs=[s for s in trace["signals"] if s["actor"]==actor and s["kind"]=="event" and
                s["name"]==trace["input"] and s["before"]!=s["after"]]
        require(len(inputs)==len(spans),"Missing or duplicate action input")
        for rows,request in zip(spans,inputs):
            first=rows[0][1][0]
            require(first["owner"]==request["owner"] and abs(first["draw"]-request["draw"])<=1,
                    "Unattributed action")
            times=[t for _,(_,t) in rows]
            require(len(times)>=5,"Short action")
            if markers:
                world=[poses[f["seq"]]["supports"] for _,(f,_) in rows]
                motion.append({name:round(max(math.dist(w[i],world[0][i]) for w in world),3)
                               for i,name in enumerate(markers)})
            rates.append(round(60*statistics.median(y-x for x,y in zip(times,times[1:])),4))
            trigger=hit_time(trace["files"][first["owner"]-1],trace["clip"])
            hits=[(i,f) for i,(_, (f,t)) in enumerate(rows) if f["seq"] in receipts]
            if trigger or hits:
                require(len(hits)==1,"Missing or repeated HitFrame")
                i,f=hits[0]
                if trigger:
                    require(abs(times[i]-trigger)<=rates[-1]/60+.0001 and
                            (not i or times[i-1]<trigger+.0001),"Hit outside local clip crossing")
                used.append(f["seq"])
                contacts.append(i+1)
                if f["owner"]>1:
                    preview=trace["revisions"][f["owner"]-2]["request"]
                    if preview.startswith("hit:"):
                        require(i+1==int(preview[4:]),"Missed requested contact step")
        require(len(rates)==2*count+1,"Missing action: "+str(rates))
        require(not contacts or len(contacts)==len(rates),"Partial contact sequence")
        if actor==a:
            for i,revision in enumerate(trace["revisions"]):
                if "measurement" in revision:
                    m=revision["measurement"]
                    require(abs(m["rate"]-rates[2*i])<.01 and
                            (m["hitStep"] is None or m["hitStep"]==contacts[2*i]),"Stale action feedback")
        baseline=rates[0]
        wanted=[baseline]+[x for r in trace["revisions"] for x in (r["rate"] if actor==a else baseline,baseline)]
        require(all(abs(x-y)<.01 for x,y in zip(rates,wanted)),f"Unexpected rate: {rates} vs {wanted}")
        measures[actor]=dict(generations=[g for g,_ in gens],rates=rates,hitSteps=contacts)
        if trace.get("local"): measures[actor]["linkedWords"]=check_local_links(trace,actor,frames)
        if markers: measures[actor]["worldExcursion"]=motion
    require(sorted(used)==sorted(receipts),"Unattributed or duplicate HitFrame")
    require(measures[a]["rates"][::2]==measures[b]["rates"][::2],"Peer baseline mismatch")
    return measures


def main():
    if len(sys.argv)==3 and sys.argv[1]=="--offline":
        print(verify(json.loads(Path(sys.argv[2]).read_bytes())))
        return
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project")
    parser.add_argument("actor")
    parser.add_argument("--data",type=Path,required=True)
    parser.add_argument("--plugin",type=Path,action="append",default=[])
    quiet=parser.add_mutually_exclusive_group(required=True)
    quiet.add_argument("--rest",help="Unique resting clip generator")
    quiet.add_argument("--rest-state",help="Verified rest machine and state, e.g. RootBehavior:0")
    parser.add_argument("--event",required=True)
    parser.add_argument("--clip",required=True)
    parser.add_argument("--bone",action="append",default=[],help="World-space marker, up to eight")
    parser.add_argument("--span",type=int,default=125)
    parser.add_argument("--revision",action="append",required=True,help="Behavior HKX, clip rate, hit:N, or Fellrunner probe")
    parser.add_argument("--local",action="append",default=[],help="Allow an added project-local scalar Name:bool or Name:real")
    parser.add_argument("--dll",type=Path)
    parser.add_argument("--replay",type=Path,default=REPLAY)
    opt=parser.parse_args()
    if "probe" in opt.revision:
        require(opt.project=="FellrunnerProject" and opt.clip=="AttackBite","Expected Fellrunner Bite")
        opt.local.extend(["hleProbeFast:bool","hleProbeRate:real"])
    require(len(set(opt.bone))==len(opt.bone)<=8 and all(0<len(b.encode())<64 for b in opt.bone),
            "Expected up to eight distinct markers")
    opt.state=None
    if opt.rest_state:
        opt.rest,state=opt.rest_state.rsplit(":",1)
        opt.state=int(state)
    require(1<=len(opt.revision)<=6 and 60<=opt.span<=400 and
            (1+2*len(opt.revision))*opt.span+100*len(opt.revision)<2700,"Invalid live window")
    if os.environ.get("SKYRIM_RUNTIME_LOCKED")!="1":
        os.execv("./skyrim-session.sh",["./skyrim-session.sh",sys.executable,*sys.argv])
    work=Path(tempfile.mkdtemp(prefix="live-graph-",dir=OUT))
    print(work,flush=True)
    animation=AnimationWriter(opt.data,work/"history",opt.project)
    graph=Live(animation,opt,work)
    args=argparse.Namespace(project=opt.project,creatures=None,curve_smoke=False,gallery=False,smoke=False,
        movt_smoke=False,screenshot=False,graph_smoke=None,animation_smoke=False,event_smoke=False,travel_smoke=False)
    actors.capture(args,work.name+"/trace",cold=True,animation=animation,graph=graph)
    result=verify(json.loads((work/"trace.json").read_bytes()))
    (work/"verified.json").write_text(json.dumps(result,indent=2))
    print(result)


if __name__=="__main__":
    main()
