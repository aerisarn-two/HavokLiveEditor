"""Horse graph retirement in a disposable QASmoke session (AE 1.7.104)."""
import re

from idle_probe import roster
from preview import CONTACT, GAME, TRIAL
from speed_write import digest, staged
from verify import require


def trace_choice(va,command,pointer):
    bp = re.search(r"Breakpoint (\d+) at ",command(f"break *{va[59382]:#x}"))
    require(bp,"No transition application breakpoint")
    for _ in range(60):
        require(f"Stopped on breakpoint {bp[1]} at " in command("cont",80),"Missed 59382")
        if int(command("print $r9").strip(),16)&0xffffffff!=129:
            continue
        stack = command("bt")
        require("onApply" in stack and "replayPrivate" in stack,"Unexpected transition caller")
        choices = int(command("print $r8").strip(),16)
        machine = int(command("print $rcx").strip(),16)
        edges = pointer(pointer(pointer(pointer(machine+0x90))+0x50)+0x10)
        choice = pointer(choices)
        require(pointer(choices+8)&0xffffffff==1 and pointer(choice)==0x0000ffff00000000 and
                pointer(choice+8)==0x00000015ffff0000,"Expected two private edge-zero references")
        require(pointer(edges+4*0x48+0x30)==(21<<32)|129 and pointer(edges+4*0x48+0x38)==1<<32,
                "Changed shared Attack2 edge")
        print("59382: event 129, private edge 0, stock edge 4 still targets nested state 1")
        command(f"delete break {bp[1]}")
        return
    raise RuntimeError("Missing selected attack")


def trace(va, command, pointer, session, candidate=None, mode=None):
    probes, rows = {}, []
    tokens = {0:0}
    isolated = mode in ("stage","swap","sync","blend")

    def watch(key):
        bp = re.search(r"Breakpoint (\d+) at ",command(f"break *{va[key]:#x}"))
        require(bp,f"Cannot watch {key}")
        probes[bp[1]] = key

    def reg(name):
        return int(command(f"print ${name}").strip(),16)

    def word(address):
        return pointer(address) & 0xffffffff

    def maps(graph):
        return dict(eventMap=pointer(graph+0xb8),variableMap=pointer(graph+0xc8),
                    staticNodes=word(graph+0x128)&0xffff)

    def snapshot(actor):
        require(pointer(actor)==va[207886],"Expected Character")
        process = pointer(actor+0xf8)
        middle = pointer(process+8) if process else 0
        manager = pointer(middle+0x1a8) if middle else 0
        state = dict(actor=f"{word(actor+0x14):08X}",ref=actor,process=process,manager=manager,
                     disabled=bool(word(actor+0x10)&0x800))
        if not manager:
            return state
        require(pointer(manager)==va[232742] and word(manager+0x50)==1 and word(manager+0xb0)==0,
                "Unexpected horse manager")
        slot = manager+0x48
        wrapper = pointer(slot if word(manager+0x40)&0x80000000 else pointer(slot))
        require(pointer(wrapper)==va[232870] and pointer(wrapper+0x210)==actor,"Wrong wrapper")
        graph = pointer(wrapper+0x208)
        require(pointer(graph)==va[220287],"Wrong behavior graph")
        require(state["manager"]+0x70==pointer(middle+0x1b0),"Stale manager cache")
        data = pointer(graph+0x88)
        symbols = pointer(data+0x78)
        return state | maps(graph) | dict(managerB4=word(manager+0xb4),wrapper=wrapper,model=pointer(wrapper+0x218),graph=graph,project=pointer(wrapper+0x200),
                            template=pointer(graph+0x80),data=data,events=word(symbols+0x18),
                            values=pointer(graph+0xd8),cache=pointer(middle+0x1b0))

    watch(38048)
    watch(50790)
    if mode in ("sync","blend"):
        va = va | {"inputID":va[63591]+0xde}
    attacks = 0
    for _ in range(300):
        response = command("cont",100)
        bp = re.search(r"Stopped on breakpoint (\d+) at ",response)
        if not bp or bp[1] not in probes:
            command("bt")
            raise RuntimeError(response[-500:])
        key = probes[bp[1]]
        draw = TRIAL.unpack_from(session,CONTACT)[3]
        obj = reg("rcx")
        if key==50790:
            if session[CONTACT+4]:
                require(obj==pointer(va[400802]),"Wrong camera")
                command("bt")
                return rows
            continue
        row = dict(id=key,draw=draw,obj=obj)
        if key==38048:
            tag = pointer(reg("rdx"))
            name = command(f"x/s {tag:#x}").strip() if tag else ""
            # BSFixedString can retain a different spelling from the HKX.
            if name.casefold()!="attackstart_attack2" and not (isolated and name.casefold()=="idlechairsitting"):
                continue
            require("havokliveeditor" in command("bt").lower(),"Unexpected attack caller")
            row.update(snapshot(obj-0x38))
            row["input"] = name
            if mode in ("sync","blend"):
                # Only break inside the wrapper for our synchronous replay.
                # Idle AI also enters 63591 on animation workers.
                watch("inputID")
            attacks += 1
            if attacks==2:
                if not isolated:
                    for probe in (40255,37267,19801,19800,19728,37178):
                        watch(probe)
                for probe in (39841,63411,63758,58394,58331,58328,63585):
                    watch(probe)
                if isolated:
                    for probe in (32893,63872,63453,63454,63456,63596,32900,63586):
                        watch(probe)
                if candidate is not None or isolated:
                    for probe in (63844,63948,63455,63845,63847,58340,58350,58352,58464):
                        watch(probe)
                    va = va | {"asset":va[63948]+0x43}
                    watch("asset")
        elif key=="inputID":
            name = command(f'x/s {pointer(reg("r14")):#x}').strip()
            if name.casefold() not in ("attackstart_attack2","idlechairsitting"):
                continue
            row.update(wrapper=reg("rsi"),input=name,local=reg("rdi")&0xffffffff)
            command(f"delete break {bp[1]}")
            del probes[bp[1]]
        elif key in (40255,37267,19801,19800,19728,37178):
            if word(obj+0x14) not in roster(session):
                continue
            if key in (40255,37267,19800):
                row.update(snapshot(obj))
            if key==19800 and candidate is not None:
                from graph_trace import HORSE, STOCK
                path = GAME/"Data"/HORSE
                require(row["disabled"] and not row["manager"] and digest(path.read_bytes())==STOCK,
                        "Expected disabled actor and stock loose file")
                with staged(path,candidate) as temp:
                    temp.replace(path)
                require(path.read_bytes()==candidate,"Replacement changed")
                row["replacement"] = digest(candidate)
            if key==37178:
                row["model"] = reg("rdx")
        elif key==39841:
            middle = pointer(obj+8)
            row.update(old=pointer(middle+0x1a8) if middle else 0,new=pointer(reg("rdx")))
        elif key in (63453,63454,63455,63456):
            row["state"] = word(obj+0x168)
        elif key==63872:
            row.update(resources=word(obj+0x58),handle=pointer(obj+0x70))
        elif key==63585:
            row.update(path=command(f'x/s {reg("rdx"):#x}').strip(),ref=pointer(obj+0x210))
        elif key==63596:
            row.update(model=reg("rdx"))
        elif key==32900:
            row.update(manager=pointer(reg("rdx")))
        elif key==63586:
            graph = pointer(obj+0x208)
            row.update(graph=graph,model=pointer(obj+0x218),project=pointer(obj+0x200))
            row.update(maps(graph))
        elif key==63844:
            row["wrapper"] = reg("r8")-0xc0
        elif key==63948:
            require(pointer(reg("rsp"))==va[63844]+0x18c,"Unexpected behavior lookup caller")
            row["path"] = command(f'x/s {reg("rdx"):#x}').strip()
            row["loader"] = pointer(pointer(reg("r8"))+0x18)-va[63948]+0xbe5b10
            require(row["loader"]==va[63873]-va[63948]+0xbe5b10,"Unexpected graph asset loader")
        elif key=="asset":
            row["source"] = reg("rax")
            if row["source"]:
                row.update(maps(row["source"]))
        elif key==63847:
            caller = pointer(reg("rsp"))
            require(caller in (va[63585]+0x31d,va[63585]+0x1956),"Unexpected graph constructor caller")
            row.update(wrapper=obj-0xc0,source=reg("rdx"),cached=caller==va[63585]+0x1956)
        elif key==58340:
            row.update(template=pointer(obj+0x80),data=pointer(obj+0x88),override=reg("rdx"))
            row.update(maps(obj))
        elif key in (58350,58352):
            row["bindingMap"] = reg("rdx")
        elif key==58464:
            row.update(wrapper=obj-0xc0,graph=reg("rdx"))
            if row["graph"]:
                row.update(maps(row["graph"]))
        elif key in (63411,63758,58394):
            row["flags"] = reg("rdx") & 0xff
        if key!=38048:
            command("bt")
        for field in ("obj","ref","process","manager","wrapper","model","graph","template","data",
                      "values","cache","old","new","source","override","project","eventMap","variableMap","bindingMap","handle"):
            if field in row:
                row[field] = tokens.setdefault(row[field],len(tokens))
        rows.append(row)
        print(row,flush=True)
    raise RuntimeError("Graph lifetime probe exhausted")


def single(rows,key):
    hits = [r for r in rows if r["id"]==key]
    require(len(hits)==1,f"Missing or repeated {key}")
    return hits[0]


def check_staging(rows,old):
    build = single(rows,63585)
    wrapper = build["obj"]
    lookup = single(rows,63948)
    require(single(rows,32893)["obj"]==old["obj"] and build["ref"]==old["ref"] and
            build["path"]==r"Actors\Horse\HLE01Project.hkx" and
            single(rows,63844)["wrapper"]==wrapper!=old["wrapper"] and
            lookup["path"]==r"Behaviors\HLE01Behavior.hkx" and lookup["loader"]==0xbe1770,
            "Wrong isolated load path")
    asset = single(rows,"asset")
    require(asset["source"] and not any(asset[k] for k in ("eventMap","variableMap","staticNodes")),
            "Expected unlinked source")
    db = single(rows,63453)["obj"]
    states = [(r["id"],r["state"]) for r in rows if r.get("obj")==db and "state" in r]
    require(db and db!=old["project"] and states==[(63453,0),(63454,1),(63455,2),(63456,3)]
            and single(rows,63845)["obj"]==asset["source"],"Missing private project initialization")
    loaders = [r for r in rows if r["id"]==63872 and r["handle"]]
    require(len(loaders)==1 and loaders[0]["resources"]==4,"Wrong project dependency load")
    instantiate = single(rows,63847)
    clone = single(rows,58340)
    require(not instantiate["cached"] and instantiate["wrapper"]==wrapper and
            asset["source"]==instantiate["source"]==clone["obj"] and not clone["override"] and
            all(clone[k] and clone[k]!=old[k] for k in ("template","data")),"Wrong staged clone source")
    assignments = [r for r in rows if r["id"]==58464 and r["wrapper"]==wrapper]
    assigned = [r for r in assignments if r["graph"] and r["graph"]!=asset["source"]]
    require(len(assigned)==1 and assigned[0]["graph"]!=old["graph"],"Missing staged clone")
    graph = assigned[0]["graph"]
    for key,field in ((58350,"eventMap"),(58352,"variableMap")):
        require(clone[field] and clone[field]!=old[field] and clone["staticNodes"]==177 and
                assigned[0][field]==clone[field] and assigned[0]["staticNodes"]==177 and
                all(any(r["id"]==key and r["obj"]==obj and r["bindingMap"]==clone[field] for r in rows)
                    for obj in (asset["source"],graph)),"Invalid staged "+field)
    require(not any(r["id"] in (32900,39841,58328,58331,63596) for r in rows),"Published rejected graph")
    require(not assignments[-1]["graph"] and rows.index(assignments[-1])>rows.index(assigned[0]) and
            [(r["id"],r["obj"]) for r in rows if r["id"] in (58394,63758) and r["flags"]&1]
            ==[(58394,graph),(63758,wrapper)],"Leaked staged wrapper/graph")
    require(any(r["id"]==58394 and r["obj"]==asset["source"] and not r["flags"]
                for r in rows[rows.index(single(rows,63758))+1:]),"No delayed source cleanup")
    for obj in (graph,asset["source"]):
        require([r["id"] for r in rows if r["obj"]==obj and r.get("bindingMap")==0]==[58350,58352],
                "Missing staged map release")


def check_swap(rows,old,new,control,restore):
    require(all(old[k]==new[k]!=0 for k in ("ref","process","model")) and
            all(new[k] and new[k] not in (old[k],control[k]) for k in ("manager","wrapper","cache","graph","values")),
            "Expected new manager on the same actor and model")
    require(new["events"]==141 and new["staticNodes"]==177 and
            all(new[k] and new[k]!=old[k] and (new[k]==control[k])==restore
                for k in ("project","template","data","eventMap","variableMap")),
            "Wrong live project or symbol maps")
    build = single(rows,63585)
    name = "Horse" if restore else "HLE01"
    require(build["obj"]==new["wrapper"] and build["ref"]==new["ref"] and
            build["path"]==f"Actors\\Horse\\{name}Project.hkx" and
            single(rows,63948)["path"]==f"Behaviors\\{name}Behavior.hkx","Unexpected swap path")
    source = single(rows,"asset")["source"]
    clone = single(rows,58340)
    instantiate = single(rows,63847)
    require(source==clone["obj"]==instantiate["source"] and
            instantiate["wrapper"]==new["wrapper"] and instantiate["cached"]==restore and
            single(rows,63455)["obj"]==new["project"] and
            all(new[k]==clone[k] for k in ("template","data","eventMap","variableMap","staticNodes")),
            "Attached graph differs from clone source")
    attach,assign,activate,bind = (single(rows,k) for k in (32900,39841,63586,63596))
    require(attach["obj"]==old["obj"] and attach["manager"]==new["manager"] and
            assign["obj"]==old["process"] and assign["old"]==old["manager"] and assign["new"]==new["manager"] and
            activate["obj"]==bind["obj"]==new["wrapper"] and bind["model"]==new["model"] and
            all(new[k]==activate[k] for k in ("graph","project","eventMap","variableMap","staticNodes")) and
            single(rows,58328)["obj"]==new["graph"],"Unverified manager activation or model binding")
    teardown = [(63411,old["manager"]),(63758,old["wrapper"]),(58331,old["graph"]),(58394,old["graph"])]
    require([(r["id"],r["obj"]) for r in rows if r["id"] in (63411,63758,58331,58394)
             and r.get("flags",1)&1]==teardown,"Missing outgoing manager teardown")
    require([r["id"] for r in rows if r["obj"]==old["graph"] and r.get("bindingMap")==0]==[58350,58352],
            "Outgoing graph retained maps")
    return source


def isolated_report(data,swap,*,stock_input=False):
    from graph_trace import STOCK, REVISION, ISOLATED_HASHES, analyze
    debug = data["debug"]
    first,peer = debug["actors"]
    rows = debug["lifetime"]
    require([g["hash"] for g in debug["files"]]==[STOCK,REVISION] and
            debug["assets"]==ISOLATED_HASHES and
            all(debug["files"][0][k]==debug["files"][1][k] for k in ("events","variables")),
            "Wrong behavior fixture")
    attacks = [r for r in rows if r["id"]==38048]
    require([r["actor"] for r in attacks]==[first,peer]*(3 if swap else 2),"Missing attack pair")
    old,control = attacks[:2]
    require(all(old[k]==control[k]!=0 for k in ("project","template","data","eventMap","variableMap")) and
            all(old[k]!=control[k] for k in ("ref","process","model","manager","wrapper","graph","values","cache")),
            "Expected two actors sharing stock behavior")
    require([a["input"].casefold() for a in attacks]==["idlechairsitting" if swap and not stock_input and i==2 else "attackstart_attack2"
                                                      for i in range(len(attacks))],"Wrong replay input")
    revisions = [s for s in debug["signals"] if s["kind"]=="revision"]
    expected = [(200,1,1,0)]
    if swap:
        expected += [(270,2,1,1),(500,1,1,1)]
    require(all(r["actor"]==first and 1<=r["draw"]-r["key"]<=42 for r in revisions) and
            [(r["key"],r["owner"],r["before"],r["after"]) for r in revisions]==expected,
            f"Missing validation or attachment: {revisions}")
    # Rendering can advance during the synchronous build. Resource disposal
    # follows on a later update; bracket it by requests, not a single draw.
    check_staging([r for r in rows if 200<r["draw"]<=270],old)
    if swap:
        private = check_swap([r for r in rows if 270<r["draw"]<=500],old,attacks[2],control,False)
        restore = [r for r in rows if r["draw"]>500]
        check_swap(restore,attacks[2],attacks[4],control,True)
        require(any(r["id"]==58394 and r["obj"]==private and not r["flags"] for r in restore),
                "Private source not released after restore")
    fields = ("ref","process","model","manager","cache","wrapper","graph","values","project","template","data",
              "eventMap","variableMap","staticNodes","events")
    for r in attacks:
        if r["actor"]==peer or not swap:
            baseline = control if r["actor"]==peer else old
            require(all(r[k]==baseline[k] for k in fields),"Unexpected change to control graph")
    ends = sorted((s for s in debug["signals"] if s["kind"]=="retirement"),key=lambda s:s["order"])
    require(len(ends)==(2 if swap else 0) and all(s["actor"]==first and s["draw"]==e["draw"]
            for s,e in zip(ends,revisions[1:])),"Unexpected retirement boundary")
    results = []
    for actor in (first,peer):
        own = sorted((f for f in debug["frames"] if f["actor"]==actor),key=lambda f:f["order"])
        if actor==peer or not swap:
            require(len({f["graph"] for f in own})==1 and
                    all(b["draw"]==a["draw"]+1 and b["step"]==a["step"]+1 for a,b in zip(own,own[1:])),
                    "Uninterrupted control lost updates")
        # A draw may already be in flight when the SKSE task runs. Split
        # by ordered retirement stamps, not by scheduled draw numbers.
        cuts = [0]+([s["order"] for s in ends] if swap else [revisions[0]["order"]])+[debug["clock"]+1]
        for i,(start,end) in enumerate(zip(cuts,cuts[1:])):
            part = [f for f in own if start<f["order"]<end]
            seq = {f["seq"] for f in part}
            signals = [s for s in debug["signals"] if s["actor"]==actor and start<s["order"]<end]
            block = data | dict(tags=[e for e in data["tags"] if e["seq"] in seq])
            edited = swap and i==1 and actor==first
            if swap and actor==first:
                require(part and part[0]["step"]==1 and (i==2 or ends[i]["key"]==part[0]["graph"]) and
                        all(b["step"]==a["step"]+1 for a,b in zip(part,part[1:])),
                        "Unexpected graph generation")
            require(all(f["owner"]==(2 if edited else 1) and len(f["words"])==76 for f in part),
                    "Wrong live graph owner or variable layout")
            mode = "blend" if stock_input else "swap"
            results.append(analyze(block,actor,part,signals,mode if edited else "stage"))
    require(all(r["baseline"]<=a["draw"]<=r["edges"][0]["draw"]
                for r,a in zip(results,attacks[::2]+attacks[1::2])),
            "Dispatch does not match replay notification")
    require(len({r["graph"] for r in results})==(4 if swap else 2) and
            all((r["template"]!=results[0]["template"])==(swap and i==1) for i,r in enumerate(results)),
            "Unexpected graph or Attack2 template sharing")
    print("Validated and discarded isolated wrapper;",len(results),"attacks verified;",peer,"uninterrupted")
    if swap:
        entry = "attackStart_Attack2 #129" if stock_input else "IdleChairSitting #132"
        print(first,"stock -> private",entry,"-> stock; generations",[r["graph"] for r in results[:3]])
    return results


def check_clone_path(restored, old, control, new, again):
    require(old["project"]==control["project"]==new["project"]==again["project"]!=0,"Different project database")
    order = [63844,63948,"asset",63455,63847,58340,58350,58352,58464]
    path = [r for r in restored if r["id"] in order or r["id"]==63845]
    require([r["id"] for r in path]==order,"Unexpected behavior build path")
    resolve,lookup,asset,claim,instantiate,clone,events,variables,assign = path
    require(lookup["path"].replace("\\","/").lower()=="behaviors/horsebehavior.hkx" and
            lookup["loader"]==0xbe1770 and asset["source"]==instantiate["source"]!=0,
            "Unexpected resolved asset")
    require(resolve["wrapper"]==instantiate["wrapper"]==assign["wrapper"]==new["wrapper"] and
            assign["graph"]==new["graph"],"Unrelated graph assignment")
    require(claim["obj"]==old["project"] and claim["state"]==4 and instantiate["cached"],
            "Expected linked project reuse")
    require(instantiate["source"]==clone["obj"] and not clone["override"] and
            clone["template"]==old["template"] and clone["data"]==old["data"],
            "Unexpected graph clone source")
    for row,key in ((events,"eventMap"),(variables,"variableMap")):
        require(row["obj"]==new["graph"] and row["bindingMap"] and
                all(r[key]==row["bindingMap"] and r["staticNodes"]==177
                    for r in (old,control,asset,clone,assign,new,again)),"Changed shared "+key)


def report(data,replace=False):
    from graph_trace import FIXTURE, STOCK, analyze, sources
    debug = data["debug"]
    first, peer = debug["actors"]
    rows = debug["lifetime"]
    attacks = [r for r in rows if r["id"]==38048]
    require([r["actor"] for r in attacks]==[first,peer,first,peer],"Missing paired replays")
    old, control, new, again = attacks
    def single(key):
        hits = [r for r in rows if r["id"]==key and r["actor"]==first]
        require(len(hits)==1,f"Missing or repeated {key}")
        return hits[0]
    reset,disable,enable = map(single,(40255,37267,19800))
    require(len(debug["files"])==1 and debug["files"][0]["hash"]==STOCK,"Unexpected starting behavior")
    if replace:
        require(enable.get("replacement")==FIXTURE,"Unexpected staged transition")
        require(old["events"]==control["events"]==new["events"]==again["events"]==141,
                "Behavior event table changed after replacement")
    else:
        require("replacement" not in enable,"Expected unmodified control")
    require(old["draw"]<reset["draw"]<disable["draw"]<enable["draw"]<new["draw"] and
            all(r["ref"]==old["ref"] for r in (reset,disable,enable,new)) and
            enable["disabled"] and not enable["manager"] and not new["disabled"],"Invalid actor cycle")
    identity = ("ref","process","manager","wrapper","graph","values","template","data","cache")
    for r in (old,control,reset,disable,new,again):
        require(all(r[k] for k in identity),"Invalid manager/cache link")
    require(all(old[k]==reset[k]==disable[k] for k in identity),"Refresh changed graph ownership")
    require(all(control[k]==again[k] for k in identity),"Peer identity changed")
    for k in ("data","template"):
        require(old[k]==control[k]==new[k],"Shared "+k+" changed")
    for k in ("ref","process","manager","wrapper","graph","values","cache"):
        require(control[k] not in (old[k],new[k]),"Peer shares "+k)

    retired = rows[rows.index(disable)+1:rows.index(enable)]
    require(any(r["id"]==39841 and r["obj"]==old["process"] and r["old"]==old["manager"]
                and not r["new"] for r in retired),"Missing manager detach")
    require(any(r["id"]==19728 and r["obj"]==old["ref"] for r in retired),"Missing 3D unload")
    deactivated = [r for r in retired if r["id"]==58331 and r["obj"]==old["graph"]]
    require(len(deactivated)==1,"Missing graph deactivation")
    for key,field in ((63411,"manager"),(63758,"wrapper"),(58394,"graph")):
        require(sum(r["id"]==key and r["obj"]==old[field] and r["flags"]&1 for r in retired)==1,
                "Missing retirement of "+field)
        require(not any(r["id"]==key and r["obj"]==control[field] for r in rows),"Retired peer "+field)
    teardown = [(63411,old["manager"]),(63758,old["wrapper"]),(58331,old["graph"]),(58394,old["graph"])]
    require([(r["id"],r["obj"]) for r in retired if (r["id"],r["obj"]) in teardown]==teardown,
            "Unexpected graph teardown order")
    restored = rows[rows.index(enable)+1:rows.index(new)]
    if replace:
        check_clone_path(restored,old,control,new,again)
        require([(r["id"],r["bindingMap"]) for r in retired
                 if r["id"] in (58350,58352) and r["obj"]==old["graph"]]==[(58350,0),(58352,0)],
                "Missing old graph map release")
    require(any(r["id"]==63585 and r["obj"]==new["wrapper"] for r in restored),"Missing wrapper build")
    require(any(r["id"]==39841 and r["obj"]==new["process"] and r["new"]==new["manager"]
                for r in restored),"Missing new manager")
    require(any(r["id"]==58328 and r["obj"]==new["graph"] for r in restored),"Missing graph activation")

    frames = debug["frames"]
    cutoff = deactivated[0]["draw"]
    ends = [s for s in debug["signals"] if s["kind"]=="retirement" and s["actor"] in (first,peer)]
    require(len(ends)==1 and ends[0]["actor"]==first and ends[0]["draw"]==cutoff,
            "Missing debugger retirement")
    deleted = [f for f in frames if f["actor"]==first and
               any(e["tag"]=="GraphDeleting" and e["seq"]==f["seq"] for e in data["tags"])]
    require(len(deleted)==1 and deleted[0]["graph"]==ends[0]["key"] and deleted[0]["order"]<ends[0]["order"],
            "Missing GraphDeleting receipt")
    require(not any(f["actor"]==first and cutoff<=f["draw"]<enable["draw"] for f in frames),
            "Disabled horse kept updating")
    index = sources(debug)
    results = []
    for actor in (first,peer):
        own = [f for f in frames if f["actor"]==actor]
        if actor==peer:
            require(len({f["graph"] for f in own})==1 and
                    all(b["draw"]==a["draw"]+1 and b["step"]==a["step"]+1 for a,b in zip(own,own[1:])),
                    "Peer lost updates")
        for start,end in ((0,cutoff),(enable["draw"],data["draws"]+1)):
            part = [f for f in own if start<=f["draw"]<end]
            if actor==first:
                require(part and part[0]["step"]==1 and (part[0]["graph"]==ends[0]["key"])==(start==0),
                        "Expected a distinct graph generation")
            roots = {n["clone"] for f in part for n in f["nodes"]
                     if n["source"] and index[n["source"]][1]["name"]=="HorseRootBehavior"}
            require(len(roots)==1,"Root clone changed within generation")
            seq = {f["seq"] for f in part}
            signals = [s for s in debug["signals"] if s["actor"]==actor and start<=s["draw"]<end]
            replay = data | dict(tags=[e for e in data["tags"] if e["seq"] in seq])
            results.append(analyze(replay,actor,part,signals,"lifetime") | dict(root=roots.pop()))
    require(len({r["template"] for r in results})==1,"Attack2 lost shared template")
    for a,b in zip(results[:2],results[2:]):
        require(a["graph"]!=b["graph"] and a["clone"]!=b["clone"] and
                b["edges"][0]["draw"]-a["edges"][0]["draw"]==30,"Invalid paired attacks")
    require(results[2]["root"]==results[3]["root"] and
            results[2]["root"] not in (results[0]["root"],results[1]["root"]),"Peer root clone mismatch")
    print("Retired",first,"at",cutoff,"enabled at",enable["draw"],
          "reused addresses:",[k for k in identity if k not in ("ref","template","data") and old[k]==new[k]])
    print("Four attacks verified; peer",peer,"kept updating")
    if replace:
        print("Rebuilt manager retained the stock 141-event template after loose replacement")
    return results
