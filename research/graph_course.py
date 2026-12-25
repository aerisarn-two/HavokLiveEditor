"""Paired movement after a quiet graph replacement, AE 1.7.104."""
from collections import defaultdict
import math
import re
import struct
from graph_sync import check_links
from graph_trace import sources, variables
from preview import ACTOR, CONTACT, ROSTER, TRIAL
from verify import require


def trace_course(va,command,pointer,session):
    def watch(key):
        bp = re.search(r"Breakpoint (\d+) at ",command(f"break *{va[key]:#x}"))
        require(bp,f"Cannot observe {key}")
        return bp[1]

    path = watch(37893)
    end = watch(50790)
    calls = []
    for _ in range(24):
        # Software Vulkan can take over ten minutes from the second path
        # request through the final audit and camera stop.
        response = command("cont",900)
        stop = re.search(r"Stopped on breakpoint (\d+) at ",response)
        if not stop or stop[1] not in (path,end):
            command("bt")
            raise RuntimeError(response[-500:])
        if stop[1]==end:
            if session[CONTACT+4]:
                require(int(command("print $rcx").strip(),16)==pointer(va[400802]),"Wrong camera")
                command("bt")
                return calls
            continue
        if "graphCourse" not in command("bt"):
            continue
        forms,positions = [],[]
        for reg,slot in zip(("rcx","rdx"),(len(calls),len(calls)+2)):
            ref = int(command("print $"+reg).strip(),16)
            form = pointer(ref+0x14)&0xffffffff
            require(form==ACTOR.unpack_from(session,ROSTER+slot*ACTOR.size)[0],"Wrong course actor")
            forms.append(f"{form:08X}")
            positions.append(struct.unpack("<ff",pointer(ref+0x54).to_bytes(8,"little")))
        calls.append(dict(actor=forms[0],target=forms[1],draw=TRIAL.unpack_from(session,CONTACT)[3],
                          startXY=positions[0],targetXY=positions[1]))
        if len(calls)==2:
            command(f"delete break {path}")
    raise RuntimeError("Missed end of graph course")


def check_braking(d,frames,actor,first):
    probes = [s for s in d["signals"] if s["actor"]==actor and s["kind"]=="braking"]
    require(len(probes)==1 and first is not None,"Missing non-forward channel probe")
    probe, = probes
    requested = next(f for f in frames if f["draw"]==first[0])
    latest = next(f for f in reversed(frames) if f["order"]<probe["order"])
    require(probe["key"]==requested["step"] and probe["clone"]==requested["graph"]==latest["graph"]
            and probe["owner"]==latest["owner"] and requested["order"]<probe["order"]
            and 0<=probe["draw"]-requested["draw"]<=2 and 0<=latest["step"]-requested["step"]<=1,
            "Late or unrelated braking probe")
    require(probe["name"]=="Direction" and probe["before"]==probe["after"]==latest["words"][45]
            and probe["phase"]==first[1] and .001<variables(d,latest)["Direction"]<.999,
            "Direction channel missed the non-forward interval")
    i = frames.index(requested)
    require(0<i<len(frames)-1 and
            variables(d,frames[i-1])["Speed"]>variables(d,requested)["Speed"]>
            variables(d,frames[i+1])["Speed"]>0,"Direction probe outside braking")
    return (requested["draw"],probe["draw"],latest["step"]-requested["step"],probe["phase"])


def verify_course(data,*,angled=False,brake=False):
    from graph_trace import STOCK, REVISION, ISOLATED_HASHES
    d = data["debug"]
    first,peer = d["actors"]
    require(d["assets"]==ISOLATED_HASHES and [g["hash"] for g in d["files"]]==[STOCK,REVISION],
            "Wrong course assets")
    for g in d["files"]:
        links = [b for n in g["nodes"] if n["name"]=="BSSpeedSamplerModifier"
                 for b in n["bindings"] or [] if b["member"]=="direction"]
        require(len(links)==1 and links[0]["kind"]==0 and links[0]["variable"]==45 and
                g["variables"][45]["name"]=="Direction" and g["variables"][45]["type"]==4,
                "Unexpected horse sampler direction binding")
    require([p["actor"] for p in d["paths"]]==[first,peer] and
            len({p["target"] for p in d["paths"]})==2 and all(
                data["roster"][p["target"]]["project"]=="ChickenProject" for p in d["paths"]),
            "Missing independent path requests")
    changes = [r for r in d["signals"] if r["kind"]=="revision"]
    require([(r["key"],r["owner"],r["before"],r["after"]) for r in changes]==
            [(200,1,1,0),(270,2,1,1),(945,1,1,1)] and all(
                r["actor"]==first and 1<=r["draw"]-r["key"]<=42 for r in changes),
            f"Missing validation or attachment: {changes}")
    print("Paired course:",d["paths"],"revisions:",[r["draw"] for r in changes])
    ends = sorted((s for s in d["signals"] if s["kind"]=="retirement"),key=lambda s:s["order"])
    require(len(ends)==2 and all(e["actor"]==first and e["draw"]==r["draw"]
            for e,r in zip(ends,changes[1:])),"Wrong retirement boundary")
    require(not any(s["kind"]=="migration" for s in d["signals"]),"Unexpected variable transfer")
    require(all(changes[1]["draw"]<p["draw"]<changes[2]["draw"] and 1<=p["draw"]-request<=2
                for p,request in zip(d["paths"],(320,475 if brake else 410))),"Unexpected path request time")
    if brake:
        require(all(math.dist(p["startXY"],(-1710,1327))<.1 for p in d["paths"]),
                "Mismatched braking origins")
    samples = {r["seq"]:r for r in data["queries"]+data["graphOnly"]}
    require(len(samples)==len(data["queries"])+len(data["graphOnly"]),"Duplicate motion sample")
    index = sources(d)
    audits = defaultdict(list)
    for r in d["signals"]:
        if r["kind"] in ("variableLink","eventLink","propertyLink","channelLink","cacheLink",
                         "auditHeader","actorRead","cacheAfter","vectorRead"):
            audits[r["actor"],r["draw"]].append(r)
    require(len(audits)==14,"Missing paired course audits")
    tokens = set()
    templates = {}
    results = []
    for actor in (first,peer):
        frames = sorted((f for f in d["frames"] if f["actor"]==actor),key=lambda f:f["order"])
        groups = [[],[],[]]
        for f in frames:
            i = sum(f["order"]>s["order"] for s in ends)
            require(f["owner"]==(2 if i==1 and actor==first else 1) and not f["omitted"] and
                    len(f["words"])==76,"Wrong graph owner or partial observation")
            roots = [n for n in f["nodes"] if n["source"] and n["kind"]==1 and
                     index[n["source"]][1]["name"]=="RootBehavior"]
            require(len(roots)==1 and index[roots[0]["source"]][0] is d["files"][f["owner"]-1] and
                    templates.setdefault(f["owner"],roots[0]["template"])==roots[0]["template"],
                    "Wrong root template")
            require(f["seq"] in samples,"Missing motion sample")
            row = samples[f["seq"]]
            m = row["frame"]
            require(row["form"]==actor and row["project"]==d["project"] and m and
                    m["graph"]==f["graph"] and m["step"]==f["step"],"Unrelated motion sample")
            require("actorEdit" not in row and "revision" not in row and "sampled" in row and
                    row["sampled"]==row["effective"],"Missing stock query or unexpected curve edit")
            v = variables(d,f)
            require(row["state"]==60 and row["goal"]==v["Speed"] and row["direction"]==v["Direction"]
                    and math.isfinite(row["goal"]) and math.isfinite(row["direction"]),"Wrong locomotion input")
            require(m["variable"]==53 and m["after"]==row["effective"]==v["HorseSpeedSampled"],
                    "Lost sampler write")
            groups[i].append(f)
        runs = groups if actor==first else [frames]
        for i,run in enumerate(runs):
            require(run and run[0]["graph"] not in tokens and run[0]["step"]==1 and
                    all(a["graph"]==b["graph"] and a["step"]+1==b["step"] and a["draw"]+1==b["draw"]
                        for a,b in zip(run,run[1:])),"Discontinuous or reused graph")
            tokens.add(run[0]["graph"])
            if actor==first and i<2:
                require(ends[i]["key"]==run[0]["graph"],"Wrong graph retired")
                require(variables(d,run[-1])["Speed"]==0,"Rebuilt while moving")
        observed = sorted((draw,rows) for (a,draw),rows in audits.items() if a==actor)
        require(len(observed)==7,"Missing course actor")
        for (draw,rows),planned in zip(observed,(160,320,400,500,640,780,1040)):
            require(1<=draw-planned<=2,"Unexpected audit time")
            phase = int(draw>changes[1]["draw"])+int(draw>changes[2]["draw"])
            owner = 2 if phase==1 and actor==first else 1
            wrapper = changes[phase]["clone"] if actor==first else observed[0][1][0]["clone"]
            require(rows[0]["owner"]==owner and rows[0]["clone"]==wrapper,"Cross-generation audit")
            check_links(d["files"][owner-1],rows)
            # The SKSE task can precede this draw's graph update. Use the
            # last published frame, never a later frame with the same draw.
            frame = next((f for f in reversed(frames) if f["order"]<rows[0]["order"]),None)
            require(frame and frame["owner"]==owner and 0<=draw-frame["draw"]<=1,
                    "Missing pre-audit frame")
            words = {r["key"]:r["before"] for r in rows if r["kind"]=="actorRead"}
            for r in rows:
                if r["kind"]=="channelLink":
                    require(r["after"]==words[r["phase"]],"Channel disagrees with holder")
                    require(frame["words"][int(r["phase"])]==(r["after"] & 0xffffffff),
                            "Channel disagrees with graph frame")
        result = measure(d,actor,groups[1],samples,index,observed,angled=angled)
        if brake:
            result["probe"] = check_braking(d,groups[1],actor,result["firstOffAxis"])
            require(result["firstBlended"],"Braking input did not reach the blend")
        active = {f["seq"]:f for f in groups[1]}
        receipts = []
        for tag in data["tags"]:
            if tag["actor"]!=actor or tag["tag"] not in ("HorseLocomotion","HorseIdle"):
                continue
            f = active.get(tag["seq"])
            require(f and any(r["kind"]=="event" and r["actor"]==actor and r["draw"]==f["draw"]
                              and r["owner"]==f["owner"] and r["name"]==tag["tag"]
                              for r in d["signals"]),"Unmatched locomotion receipt")
            receipts.append((f["draw"],tag["tag"]))
        receipts.sort()
        require(receipts and receipts[0][1]=="HorseLocomotion" and receipts[-1][1]=="HorseIdle",
                "Missing locomotion entry or return")
        results.append(dict(result,receipts=receipts))
    require(templates[1]!=templates[2],"Private template shared with control")
    for result in results:
        print(result)
    if angled:
        require(results[0]["offAxisBlends"]>0,"No non-forward sample consumed on private graph")
        print("Non-forward input consumed by both horses:",all(r["offAxisBlends"] for r in results))
    return results


def measure(debug,actor,frames,samples,index,audits,*,angled=False):
    path = next(p for p in debug["paths"] if p["actor"]==actor)
    start = path["draw"]
    motion = [f for f in frames if f["draw"]>=start]
    states = [variables(debug,f) for f in motion]
    require(states and states[0]["Speed"]==states[0]["iSyncIdleLocomotion"]==0 and
            all(abs(v["blendFast"]-.1)<1e-6 and not v["IsAttacking"] for v in states),
            "Not the unedited locomotion control")
    def onset(key):
        hits = [f["draw"] for f,v in zip(motion,states) if v[key]>0]
        require(hits,"No positive "+key)
        return hits[0]
    moving = []
    for draw,rows in audits:
        channel = next(r for r in rows if r["kind"]=="channelLink" and r["name"]=="Speed")
        speed = struct.unpack("<f",struct.pack("<i",channel["after"]))[0]
        require(math.isfinite(speed),"Invalid speed")
        if start<draw<=frames[-1]["draw"] and speed>0:
            moving.append((draw,speed))
    require(moving,"No moving channel audit")
    distance = 0
    active = []
    blended = set()
    for previous,f,v in zip(motion,motion[1:],states[1:]):
        m = samples[f["seq"]]["frame"]
        machines = {index[n["source"]][1]["name"]:n["value"] for n in f["nodes"]
                    if n["source"] and n["kind"]==1}
        if machines.get("DefaultBehavior")==1 and v["iSyncIdleLocomotion"]==1 and v["Speed"]>0:
            active.append(f)
            if m.get("parameter",0)>0 and "ForwardLocomotionBehavior" in machines:
                require(m["parameter"]==m["before"]==samples[previous["seq"]]["effective"],
                        "Forward blend did not consume previous sample")
                blended.add(previous["draw"])
    require(len(active)>=60,"No sustained locomotion")
    require(len(blended)>=30,"Missing forward blend observations")
    dx = dy = 0.
    for a,b in zip(active,active[1:]):
        if b["step"]==a["step"]+1:
            p,q = (samples[f["seq"]]["frame"]["position"][:2] for f in (a,b))
            distance += math.dist(p,q)
            dx += q[0]-p[0]
            dy += q[1]-p[1]
    require(distance>100,"No world travel")
    speed = onset("Speed")
    selector = onset("iSyncIdleLocomotion")
    result = dict(actor=actor,graph=frames[0]["graph"],speed=speed,selector=selector,lag=selector-speed,
                  sampled=onset("HorseSpeedSampled"),active=len(active),blends=len(blended),travel=distance,audits=moving)
    if angled:
        # A diagonal request in world space need not imply lateral motion
        # in actor space. Check the real endpoints after navmesh placement.
        require("startXY" in path and "targetXY" in path,"Missing path positions")
        x,y = path["startXY"]
        tx,ty = path["targetXY"]
        require(abs(tx-x-175)<.01 and abs(ty-y-550)<.01,"Unexpected diagonal target offset")
        require(dx>50 and dy>50,"No diagonal course")
        headings = [(f["draw"],samples[f["seq"]]["direction"]) for f in active]
        require(all(0<=v<=1 for _,v in headings),"Invalid normalized Direction")
        # Exclude near-forward noise on both sides of the wrap.
        off_axis = [(draw,v) for draw,v in headings if .001<v<.999]
        result.update(deltaXY=(dx,dy),worldDegrees=math.degrees(math.atan2(dx,dy)),
                      turns=sum(v["TurnDelta"]!=0 and v["Speed"]>0 for v in states),
                      directionRange=(min(v for _,v in headings),max(v for _,v in headings)),
                      offAxis=len(off_axis),firstOffAxis=next(iter(off_axis),None),
                       offAxisBlends=sum(draw in blended for draw,_ in off_axis),
                       firstBlended=bool(off_axis and off_axis[0][0] in blended))
    return result
