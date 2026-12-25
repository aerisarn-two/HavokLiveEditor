"""Engine-facing graph symbols, AE 1.7.104. Never infer ownership from a name alone."""
from collections import Counter, defaultdict
import json
import math
import re
import struct

from graph_trace import OUT, builds, digest, helper, project_index, variables
from verify import EXE, PE, check_ledger, require


# 37984 constructs these in order. 63386 filters against each wrapper.
# The two addresses are the channel vtable and its name literal (some via 15908).
CHANNELS = {
    "Speed": (207549,0x180427c), "TargetSpeed": (207551,0x191c3b8),
    "Pitch": (207553,0x191c3c4), "Roll": (207555,0x191c3cc),
    "Direction": (207557,0x1804298), "TurnDelta": (207559,0x1804288),
    "PitchDelta": (207561,0x191c3d8), "weaponSpeedMult": (207563,0x1803f28),
    "leftWeaponSpeedMult": (207565,0x1803f38), "iWantBlock": (207567,0x191c3e8),
    "bHeadTracking": (207569,0x191c3f8), "TimeDelta": (207571,0x191c408),
}
PREPARE = ("fScale","IsBeastRace","IsPlayer","IsNPC","iIsPlayer","IsFirstPerson","i1stPerson",
           "fIsFirstPerson","bHumanoidFootIKEnable","iLeftHandType","iRightHandType","FemaleOffset")


def check_links(g,rows):
    def links(kind):
        return [r for r in rows if r["kind"]==kind]

    headers = links("auditHeader")
    require(len(headers)==1,"Missing manager audit")
    h = headers[0]
    require(h["before"]==1 and h["after"]==len(g["variables"])==76 and
            h["phase"]==len(g["events"])==141 and h["weight"]==4 and
            all(r["clone"]==h["clone"] and r["owner"]==h["owner"] for r in rows),
            "Stale cache or mixed wrappers")
    ids = {v["name"].casefold():i for i,v in enumerate(g["variables"])}
    require(len(ids)==76 and len(set(n.casefold() for n in g["events"]))==141,"Ambiguous interned name")
    for kind,key in (("variableLink","variables"),("eventLink","events"),("propertyLink","properties")):
        ordered = sorted(links(kind),key=lambda r:r["key"])
        require([r["key"] for r in ordered]==list(range(len(g[key]))),"Incomplete "+kind)
        for i,r in enumerate(ordered):
            v = g[key][i]
            if kind=="eventLink":
                require(r["name"].casefold()==v.casefold() and r["before"]==g["eventFlags"][i] and
                        r["after"]==1,"Event ID, flags or reverse lookup changed: "+v)
            else:
                require(r["name"].casefold()==v["name"].casefold() and r["before"]==v["type"] and
                        r["phase"]==v["role"] and (r["after"]==v["flags"] if kind=="propertyLink" else
                        r["weight"]==v["flags"] and r["after"]==i),"Wrong variable or property link: "+v["name"])
    expected = {k.casefold():v[0] for k,v in CHANNELS.items() if k.casefold() in ids}
    channels = links("channelLink")
    require(len(channels)==len(expected)==4 and all(
        not r["before"] and r["weight"]==1 and r["phase"]==ids.get(r["name"].casefold()) for r in channels)
        and {r["name"].casefold():r["key"] for r in channels}==expected,"Wrong actor channel or value")
    scalars = [i for i,v in enumerate(g["variables"]) if v["type"] in (0,3,4)]
    reads = links("actorRead")
    require(len(scalars)==75 and sorted(r["key"] for r in reads)==scalars,"Missing holder getter")
    for r in reads:
        v = g["variables"][r["key"]]
        require(r["name"].casefold()==v["name"].casefold() and r["weight"]==1 and r["phase"]==v["type"]
                and r["after"]==(bool(r["before"]) if v["type"]==0 else r["before"]),
                "Actor getter disagrees with clone: "+v["name"])
    xyz = links("vectorRead")
    require([r["phase"] for r in xyz]==[0,1,2] and all(
        r["name"].casefold()=="targetlocation" and r["key"]==ids["targetlocation"] and
        g["variables"][r["key"]]["type"]==7 and r["weight"]==1 and r["before"]==r["after"]
        for r in xyz),"Wrong vector getter or quad slot")
    caches = []
    for kind in ("cacheLink","cacheAfter"):
        entries = links(kind)
        cache = {r["name"].casefold():r["key"] for r in entries}
        require(len(cache)==len(entries) and all(ids.get(name,-1)==idx for name,idx in cache.items()),
                "Stale or misdirected cache entry")
        caches.append(cache)
    before,after = caches
    require(len(before)==h["key"] and before.items()<=after.items() and
            {"banimationdriven","ballowrotation","bissynced","bspeedsynced","issprinting",
             "bforceidlestop"}<=before.keys() and "binjumpstate" in after,"Missing cached control")
    return len(before),len(after)


def check_events(data,results):
    d = data["debug"]
    frames = {f["seq"]:f for f in d["frames"]}
    dispatch = set()
    for s in d["signals"]:
        if s["kind"]!="event":
            continue
        require(s["owner"] in (1,2),"Unresolved event owner")
        g = d["files"][s["owner"]-1]
        i = s["key"]
        require(0<=i<len(g["events"]) and g["events"][i]==s["name"],"Wrong machine event ID")
        dispatch.add((s["actor"],s["draw"],s["owner"],s["name"].casefold()))
    receipts = defaultdict(list)
    for tag in data["tags"]:
        if tag["actor"] not in d["actors"]:
            require(tag["seq"] not in frames,"Misattributed event receipt")
            continue
        f = frames.get(tag["seq"])
        name = tag["tag"].casefold()
        require(name!="idlechairsitting","Test input echoed to actor")
        require(f and f["actor"]==tag["actor"] and
                (f["actor"],f["draw"],f["owner"],name) in dispatch,"Unmatched actor receipt: "+name)
        receipts[f["actor"],f["draw"],name].append(tag["seq"])
    clips = {f["seq"]:f for f in data["animation"]["frames"] if f["clip"]=="Attack2"}
    # One actor receipt, even when multiple nested machines saw the event.
    times = {"SoundPlay":1,"weaponSwing":20,"preHitFrame":24,"HitFrame":34,"returnToDefault":80,
             "attackStop":80,"HorseLocomotion":80,"HorseIdle":81}
    for result in results:
        start = result["baseline"]
        for name,offset in times.items():
            seq = receipts[result["actor"],start+offset,name.casefold()]
            require(len(seq)==1 and frames[seq[0]]["graph"]==result["graph"],"Missing or duplicate "+name)
            if name in ("attackStop","HorseLocomotion","HorseIdle"):
                continue
            clip = clips.get(seq[0])
            require(clip and clip["actor"]==result["actor"] and clip["binding"]==result["binding"] and not clip["truncated"]
                    and abs(clip["local"]-offset/60)<1e-5,"Wrong receipt clock: "+name)
            sources = [s for s in clip["sources"] if s["kind"]=="clone" and s["name"]==name]
            events = d["files"][frames[seq[0]]["owner"]-1]["events"]
            require(len(sources)==1 and sources[0]["id"]==events.index(name),"Wrong trigger ID: "+name)
            trigger = sources[0]
            annotation = name!="returnToDefault"
            source_name = "SoundPlay.NPCHorseAttack" if name=="SoundPlay" else name
            origin = [s for s in clip["sources"] if s["kind"]==("annotation" if annotation else "template")
                      and s["name"]==source_name]
            require(len(origin)==1 and trigger["annotation"]==annotation and
                    trigger["relative"]==origin[0]["relative"] and abs(trigger["time"]-origin[0]["time"])<1e-6
                    and (annotation or origin[0]["id"]==trigger["id"]),"Changed trigger provenance: "+name)
            threshold = trigger["time"]+(clip["duration"] if trigger["relative"] else 0)
            require(-1e-5<=clip["local"]-threshold<=1/60+1e-5,"Missed trigger threshold: "+name)
            if name=="HitFrame":
                values = variables(d,frames[seq[0]])
                require(values["IsAttacking"] and values["bAllowRotation"] and
                        not any(values[k] for k in ("bAnimationDriven","bIsSynced","bInJumpState","IsSprinting")),
                        "Unexpected engine flags at HitFrame")
    print(len(dispatch),"machine events (actor/draw/name),",sum(map(len,receipts.values())),"horse receipts")


def check_attack_onset(debug,results,*,transfer):
    """Compare the entry ramp, not the clip clock or a later idle transition."""
    lags = []
    for i,result in enumerate(results):
        entry = result["edges"][0]
        extended = transfer and i==1  # A's middle attack, on the private graph
        require(entry["variable"]=="blendFast" and entry["duration"]==(.2 if extended else .1)
                and entry["weights"]==(11 if extended else 5),"Unexpected effective FastReset duration")
        start = result["baseline"]
        rows = sorted((f for f in debug["frames"] if f["actor"]==result["actor"] and
                       f["graph"]==result["graph"] and start<=f["draw"]<=start+4),
                      key=lambda f:f["order"])
        require([f["draw"]-start for f in rows]==list(range(5)),"Incomplete attack onset")
        values = [variables(debug,f) for f in rows]
        require(values[0]["Speed"]==0 and not values[0]["IsAttacking"] and
                all(v["Speed"]>0 and v["IsAttacking"] for v in values[1:]),"Unexpected attack or Speed onset")
        selectors = [v["iSyncIdleLocomotion"] for v in values]
        expected = [0,0,0,0,1] if extended else [0,0,1,1,1]
        require(selectors==expected,f"Unexpected attack selector lag at draw {start}: {selectors}")
        lags.append(selectors.index(1)-1)
    print("Attack selector lag after first positive Speed (draws): A",lags[:3],"B",lags[3:])


def verify_sync(data,results):
    d = data["debug"]
    first,peer = d["actors"]
    g,private = d["files"]
    require(all(g[k]==private[k] for k in ("properties","eventFlags")) and
            [(n,f) for n,f in zip(g["events"],g["eventFlags"],strict=True) if f] in
            ([("SyncLeft",3),("SyncRight",3)],[("SyncRight",3),("SyncLeft",3)]),"Sync markers changed")
    signals = sorted(d["signals"],key=lambda r:r["order"])
    revisions = [s for s in signals if s["kind"]=="revision"]
    edits = [s for s in signals if s["kind"]=="migration"]
    require(len(edits)==2 and g["variables"][26]["name"]=="blendFast" and all(
        s["actor"]==first and s["owner"]==2 and s["key"]==26 and s["before"]==3+i and s["after"]==4
        and math.isclose(s["phase"],.2,abs_tol=1e-6) and abs(s["weight"]-.1*(i+1))<1e-6
        and s["order"]<revisions[i]["order"] and 0<=revisions[i]["draw"]-s["draw"]<=1
        for i,s in enumerate(edits)) and edits[1]["clone"]==revisions[1]["clone"],"Wrong type rejection or transfer")
    for f in d["frames"]:
        edited = f["actor"]==first and edits[0]["order"]<f["order"]<revisions[2]["order"]
        require(abs(variables(d,f)["blendFast"]-(.2 if edited else .1))<1e-6,"Unexpected blendFast history")
    attacks = [r for r in d["lifetime"] if r["id"]==38048]
    inputs = [r for r in d["lifetime"] if r["id"]=="inputID"]
    # Present can advance between any two stops in the same notification.
    # The wrapper lookup must sit between its actor call and root dispatch.
    ordered = sorted(results,key=lambda r:r["edges"][0]["draw"])
    require(len(inputs)==len(attacks)==len(ordered) and all(
        a["actor"]==result["actor"] and a["wrapper"]==r["wrapper"] and
        a["draw"]<=r["draw"]<=result["edges"][0]["draw"] and
        a["input"].casefold()==r["input"].casefold() and r["local"]==result["edges"][0]["id"]
        for a,r,result in zip(attacks,inputs,ordered)),"Wrapper resolved wrong event")
    audits = defaultdict(list)
    for r in signals:
        if r["kind"] in ("variableLink","eventLink","propertyLink","channelLink","cacheLink",
                         "auditHeader","actorRead","cacheAfter","vectorRead"):
            audits[r["actor"],r["draw"]].append(r)
    require(list(audits)==[(r["actor"],r["draw"]) for r in attacks],"Missing pre-dispatch audit")
    sizes = []
    for i,rows in enumerate(audits.values()):
        owner = 2 if i==2 else 1
        require(rows[0]["owner"]==owner and rows[0]["clone"]==(
            revisions[i//2]["clone"] if i%2==0 else audits[peer,attacks[1]["draw"]][0]["clone"]),
            "Audit belongs to another wrapper")
        sizes.append(check_links(d["files"][owner-1],rows))
    check_events(data,results)
    print("6 audits: 76 variable links, 75 scalar + 1 XYZ reads, 4 channels, 141 event links each; cache sizes",sizes)
    print("INT32 rejected; blendFast 0.10 -> 0.20 -> 0.10 s; peer 0.10 s")


def fixed_strings(pe,va):
    """AE 15908 literals and short, direct 11437 -> name -> call sequences.

    These are static call sites, not per-project runtime observations.
    """
    from capstone import Cs, CS_ARCH_X86, CS_MODE_64
    start = pe.va2off(pe.image_base+va[15908])
    slots = {}
    for m in re.finditer(rb"\x48\x8d\x8b(.{4}).{4}\x48\x8d\x15(.{4})",pe.d[start:start+0x2300],re.S):
        offset = int.from_bytes(m[1],"little")
        if 0x2b0<=offset<=0x5e8:
            literal = pe.off2va(start+m.end())+int.from_bytes(m[2],"little",signed=True)
            slots[offset] = dict(name=pe.cstr(literal),offset=hex(offset),sites=[])
    require(sorted(slots)==list(range(0x2b0,0x5f0,8)),"Fixed string layout changed")
    calls = {va[key]:label for key,label in (
        (32884,"getPoint3"),(32885,"setBool"),(32886,"setInt"),(32887,"setReal"),(32888,"setVector"),(32889,"setQuaternion"),
        (63607,"writeBool"),(63608,"writeReal"),(63609,"writeInt"),
        (63613,"readBool"),(63614,"readReal"),(63615,"readInt"))}
    # Movement event branches converge at +6e291b, the holder int setter.
    setter = pe.va2off(pe.image_base+0x6e291b)
    require(pe.d[setter:setter+5]==b"\xe8"+struct.pack("<i",va[32886]-0x6e2920),
            "Movement setter changed")
    _,base,_,start,size = next(s for s in pe.sections if s[0]==".text")
    md = Cs(CS_ARCH_X86,CS_MODE_64)
    for m in re.finditer(rb"\xe8(?=....)",pe.d[start:start+size],re.S):
        i = start+m.start()+5
        ip = base+m.start()+5
        if ip+struct.unpack_from("<i",pe.d,i-4)[0]!=va[11437]:
            continue
        slot = None
        for pc,_,op,args in md.disasm_lite(pe.d[i:i+48],ip):
            name = re.fullmatch(r"rdx, \[rax \+ (0x[\da-f]+)\]",args)
            if op=="lea" and name:
                slot = slots.get(int(name[1],16))
            elif args.startswith(("rdx,","edx,")) or op.startswith(("ret","j","call")):
                if slot and op in ("call","jmp"):
                    access = None
                    if op=="call" and args.startswith("0x"):
                        access = calls.get(int(args,16))
                    elif op=="jmp" and args in ("0x6e2911","0x6e2917"):
                        access = "setInt"
                    elif op=="call" and (v:=re.fullmatch(r"qword ptr \[r\w+ \+ (0x80|0x88|0x90)\]",args)):
                        access = {"0x80":"getReal","0x88":"getInt","0x90":"getBool"}[v[1]]
                    if access:
                        slot["sites"].append(dict(rva=hex(pc),access=access))
                break
    return {s["name"].casefold():s for s in slots.values()}


def check_sync_names(pe,va):
    symbols = fixed_strings(pe,va)
    synced = symbols["bissynced"]
    require(synced["name"]=="bIsSynced" and synced["offset"]=="0x578" and
            [(int(s["rva"],16),s["access"]) for s in synced["sites"]]==[
                (va[37356]+0x20d,"getBool"), (va[37988]+0xcc,"readBool"), (va[39002]+0x108,"getBool")],
            "Engine synchronization lookup changed")
    for symbol,offset,site in (("bspeedsynced","0x580",0xec),("bdisableinterp","0x588",0x10c)):
        require(symbols[symbol]["offset"]==offset and
                dict(rva=hex(va[37988]+site),access="readBool") in symbols[symbol]["sites"],
                "Wrapper fallback lookup changed: "+symbol)
    # Some consumers use a separate interned string rather than 11437.
    for name,init,storage,site,call in (
        ("bIsSynced",va[5295]+0xd,va[402604],va[32749]+0x139,b"\xff\x90\x90\0\0\0"),
        ("PairEnd",va[32797]+0x436,va[402617],va[32797]+0x228,b"\xff\x50\x08"),
    ):
        start = pe.va2off(pe.image_base+init)
        literal = init+7+struct.unpack_from("<i",pe.d,start+3)[0]
        require(pe.d[start:start+3]==b"\x48\x8d\x15" and pe.cstr(pe.image_base+literal)==name and
                pe.d[start+7:start+19]==b"\x48\x8d\x0d"+struct.pack("<i",storage-init-14)+
                b"\xe8"+struct.pack("<i",va[69161]-init-19),"Changed string initialization: "+name)
        start = pe.va2off(pe.image_base+site)
        require(pe.d[start:start+7+len(call)]==b"\x48\x8d\x15"+struct.pack("<i",storage-site-7)+call,
                "Changed name consumer: "+name)
    return symbols


def responses(kind):
    path = "meshes/responses/"+kind+"response.txt"
    raw = helper("--actor-hkx",path)
    handlers = {}
    for line in raw.decode("ascii").splitlines():
        if line.strip():
            name,handler = map(str.strip,line.split(":",1))
            require(name.casefold() not in handlers,"Duplicate response: "+name)
            handlers[name.casefold()] = handler
    return dict(path=path,hash=digest(raw),handlers=handlers)


def conflicts(files):
    collisions = []
    types = defaultdict(lambda:defaultdict(list))
    for path,g in files.items():
        for kind in ("events","variables","properties"):
            names = defaultdict(list)
            for entry in g[kind]:
                name = entry["name"].casefold()
                names[name].append(entry["id"])
                if kind=="variables":
                    types[name][entry["type"]].append(path)
            for name,ids in names.items():
                if len(ids)>1:
                    collisions.append(dict(path=path,kind=kind,name=name,ids=ids))
    return collisions,{name:groups for name,groups in types.items() if len(groups)>1}


def inventory():
    va = check_ledger()
    pe = PE(EXE)
    slots = check_sync_names(pe,va)
    actor,player = responses("actor"),responses("playercharacter")
    require(player["handlers"]["backupresponse"]=="ActorResponse","Unexpected player response chain")
    for name,(_,rva) in CHANNELS.items():
        require(pe.cstr(pe.image_base+rva)==name,"Channel literal changed: "+name)
    coverage = json.loads((OUT/"graph-coverage.json").read_bytes())["projects"]
    owners = defaultdict(list)
    for project,entry in coverage.items():
        for path in entry["files"]:
            owners[path].append(project)
    graphs = {}
    for project,entry in coverage.items():
        require("project" in entry,"Regenerate graph-coverage.json with graph_trace.py")
        index = project_index(entry["project"],{})
        require(index["entry"]==entry["entry"] and
                {g["path"]:g["hash"] for g in index["graphs"]}==entry["files"],
                "Refresh graph-coverage.json: "+project)
        graphs.update((g["path"],g) for g in index["graphs"])
    require(graphs.keys()==owners.keys(),"Incomplete creature inventory")
    # Exact, NUL-terminated PE literals are investigation leads only.
    literals = defaultdict(list)
    _,_,_,start,size = next(s for s in pe.sections if s[0]==".rdata")
    for m in re.finditer(rb"(?<=\0)[ -~]{2,150}(?=\0)",pe.d[start:start+size]):
        literals[m[0].decode().casefold()].append(hex(pe.off2va(start+m.start())-pe.image_base))
    channels = {k.casefold():v[0] for k,v in CHANNELS.items()}
    prepare = {n.casefold() for n in PREPARE}
    files = {}
    for path,g in graphs.items():
        event_rows = [dict(name=name,id=i,flags=flags,silent=bool(flags&1),syncPoint=bool(flags&2),
                           transitions=[],triggers=[],literalRVAs=literals[name.casefold()],
                           fixedSlot=slots.get(name.casefold(),{}).get("offset"),
                           actorResponse=actor["handlers"].get(name.casefold()),
                           playerOverride=player["handlers"].get(name.casefold()))
                      for i,(name,flags) in enumerate(zip(g["events"],g["eventFlags"],strict=True))]
        for key in ("variables","properties"):
            for i,v in enumerate(g[key]):
                name = v["name"].casefold()
                v.update(id=i,bindings=[],literalRVAs=literals[name])
                if key=="variables":
                    v.update(channel=channels.get(name),actorSetup=name in prepare,syncMachines=[],
                             fixedSlot=slots.get(name,{}).get("offset"),
                             accesses=sorted({s["access"] for s in slots.get(name,{}).get("sites",[])}))
        for n in g["nodes"]:
            details = n["details"] or {}
            if details.get("startMode")==1:
                i = details["syncVariable"]
                require(0<=i<len(g["variables"]),"Missing sync variable: "+path+" "+n["name"])
                g["variables"][i]["syncMachines"].append(dict(offset=n["offset"],name=n["name"],
                    states={s["id"]:s["name"] for s in details["states"]}))
            for t in details.get("triggers") or []:
                require(0<=t["id"]<len(event_rows),"Unknown trigger: "+path)
                event_rows[t["id"]]["triggers"].append(dict(clip=n["name"],offset=n["offset"],
                                                          time=t["time"],relative=t["relative"]))
            for b in n["bindings"] or []:
                table = g["properties"] if b["kind"]==1 else g["variables"]
                if b["kind"] in (0,1) and 0<=b["variable"]<len(table):
                    table[b["variable"]]["bindings"].append([n["offset"],n["name"],b["member"]])
            for e in (n["details"] or {}).get("edges",[]):
                if 0<=e["id"]<len(event_rows):
                    event_rows[e["id"]]["transitions"].append([n["offset"],n["name"],e["from"],e["to"]])
        files[path] = dict(projects=owners[path],hash=g["hash"],variables=g["variables"],
                           properties=g["properties"],events=event_rows)
    collisions,variants = conflicts(files)
    result = dict(builds=builds(),resolution="character-root",channels=CHANNELS,actorSetup=PREPARE,fixedStrings=slots,
                  caseCollisions=collisions,variableTypeVariants=variants,
                  actorResponse=actor,playerResponse=player,files=files)
    (OUT/"graph-symbols.json").write_text(json.dumps(result,indent=2))
    print(len(coverage),"projects,",len(files),"files")
    print("Case-insensitive collisions:",collisions)
    print("Type variants:",sorted(variants))
    for key in ("variables","properties","events"):
        rows = [r for f in files.values() for r in f[key]]
        print(key,len(rows),"unique names",len({r["name"].casefold() for r in rows}),
              "flags",Counter(r["flags"] for r in rows).most_common(10))
    for name in CHANNELS:
        print(name,sum(any(v["name"].casefold()==name.casefold() for v in f["variables"]) for f in files.values()))


if __name__=="__main__":
    inventory()
