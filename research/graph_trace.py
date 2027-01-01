"""Trace behavior against the exact staged HKX index in a disposable session."""
import json
import struct
from pathlib import Path
from tempfile import TemporaryDirectory

from animation_write import AnimationWriter
from event_write import digest, overrides, physical
from idle_probe import builds, roster
from preview import (CAPACITY, GAME, GRAPH, GRAPH_FRAME, GRAPH_NODE, GRAPH_SIGNAL,
                     GRAPH_SIGNALS, GRAPH_STRIDE, OUT)
from speed_write import helper
from verify import EXE, require

SIGNALS = ("event","condition","blend","control","tracepoint","retirement","revision",
           "variableLink","eventLink","channelLink","cacheLink","propertyLink","migration","auditHeader",
           "actorRead","cacheAfter","vectorRead","world","paired","mount","braking",
           "idleChoice","idleCheck","setChoice","command","randomState")
HORSE = "meshes/actors/horse/behaviors/horsebehavior.hkx"
STOCK = "4c8bb97e7cff2bce9a19ceb78fa72193fa7a2afeaf88e2747e3c08371648fb2c"
CHARACTER = "meshes/actors/horse/characters/horse.hkx"
STOCK_CHARACTER = "84ee4e18a008baffcd5bb03504d6ac9e93a8d4b4195a71c65e6077200e4bb34c"
SLOTS = "d40ea3d290aedea4017ab0f9c415ec36e247dfd523d62404c8d0859ada1e1913"
FIXTURE = "93821dbb6b2132c92c351cd127c8ab81fcc6986e95063a721c243e14d5e62246"
BRANCH = "7af44d4495cf3120818194c34a347b28f2b1439fc3d0996b44cb94ab9082fc1e"
PROBE_EVENT = "cannedTurnStrafeLeft90"
PROBE_FILE = "meshes/actors/horse/behaviors/hleprobe.hkx"
REFERENCE = {
    HORSE:"62a2b41af91ad0cc8d852fc1517ee27c43b595853801418b1da73b6ff1eff2c9",
    PROBE_FILE:"34e332b53e346a4e6370f0b09d9760e9430722dc600e78ee2fc3d8d15e9e52bc",
}
COLD = {"transition":FIXTURE,"branch":BRANCH,"reference":REFERENCE[HORSE]}
LIFETIME = ("lifetime","replace")
COURSES = ("course","angle","brake")
REBIND = ("rebind","camera","world","cross-save")
PROBED = ("branch-private","reference-private")
ISOLATED = ("stage","swap","sync","blend","mount",*PROBED,*REBIND,*COURSES)
REVISION = "b18dd66911cf65396bc9851e8f8ff877a9f2977921770295ea0ed6b3263e390d"
PRIVATE = HORSE.replace("horsebehavior","hle01behavior")
ISOLATED_HASHES = {
    "meshes/actors/horse/hle01project.hkx":"ef8cc171dc0bfedc3ed59adfc2fb64857ba2c29d3c463119aa860b812a0ff7ec",
    "meshes/actors/horse/characters/hle01.hkx":"1e7e15bd83d0384eef118ba6e84499572ded10b130e8652310020536caa98da4",
    PRIVATE:REVISION,
}
PRIVATE_CHARACTER = "meshes/actors/horse/characters/hle01.hkx"
BRANCH_HASHES = ISOLATED_HASHES | {
    PRIVATE:"59746c4ca366d9f63e1e9b4483c0fb4d6751f37261d85b57a0525d70a1dd9c0b"
}
REFERENCE_HASHES = ISOLATED_HASHES | {
    PRIVATE:"902b1ed54d63ddbfb93b0ae087ec417872230088061bd3c45fae69e10deb3579",
    PROBE_FILE:"c72fc17436db90f86374413944a021db661dcf6f50bd6d14794b89bbd2cd59c4",
}
REORDERED_HASHES = ISOLATED_HASHES | {
    PRIVATE_CHARACTER:"9f8fd931971449fda2e303af3876907d102b08babdcb2ecd57b7d89cb823e4ea"
}
SLOT_TRIALS = ("slots","slots-stock")


def check_slots(manifest,graph,*,reordered,private=False):
    character = PRIVATE_CHARACTER if private else CHARACTER
    expected = (REORDERED_HASHES if reordered else ISOLATED_HASHES) if private else {
        CHARACTER:SLOTS if reordered else STOCK_CHARACTER, HORSE:STOCK,
        "meshes/actors/horse/horseproject.hkx":"843e772d18387a9b109bedfffaae330ffc641418c13157ecd6b68f332c4344db"}
    require(manifest["character"]==character and manifest["entry"]==graph["path"]==(PRIVATE if private else HORSE)
            and graph["hash"]==expected[graph["path"]] and
            all(manifest["hashes"].get(k)==v for k,v in expected.items()) and
            manifest["hashes"][manifest["rig"]]=="3fa7b727882388f0ef6235968308e10fd04d5219fa118e104638dd359e26e708",
            "Wrong character fixture")
    slots = manifest["slots"]
    require(len(slots)==51 and all(s["index"]==i and s["available"] and s["origin"]=="Skyrim - Animations.bsa"
                                  for i,s in enumerate(slots)),"Incomplete character slots")
    paths = [s["path"] for s in slots]
    original = paths.copy()
    if reordered:
        original[0],original[1] = paths[1],paths[0]
    require(digest(json.dumps(original,separators=(",",":")).encode())==
            "3e1685354e3a48705632bb9c6ef8fa9057fa0a0ea15eed7b704adc845e68109b",
            "Unexpected character slot order")
    clips = [n for n in graph["nodes"] if n["type"]=="hkbClipGenerator"]
    require(len(clips)==65,"Unexpected horse clip count")
    for n in clips:
        b = n["details"]["binding"]
        require(b and b["path"] in paths and b["slots"]==[paths.index(b["path"])] and
                b["origin"]=="Skyrim - Animations.bsa","Wrong character link: "+n["name"])


def swap_slots(raw):
    # This fixture changes only the two digits in the character's string
    # table. The animation paths in the behavior must stay untouched.
    a,b = (f"Animations\\Attack{i}.hkx\0".encode() for i in (1,2))
    require(raw.count(a)==raw.count(b)==1 and raw.index(a)<raw.index(b),"Unexpected attack names")
    p,q = raw.index(a),raw.index(b)
    return raw[:p]+b+raw[p+len(a):q]+a+raw[q+len(b):]


def isolated_assets(mode="swap"):
    root = "meshes/actors/horse/"
    files = {}
    for path,sha,old,new in (
        ("horseproject.hkx","843e772d18387a9b109bedfffaae330ffc641418c13157ecd6b68f332c4344db",
         b"Characters\\Horse.hkx",b"Characters\\HLE01.hkx"),
        ("characters/horse.hkx",STOCK_CHARACTER,
         b"Behaviors\\HorseBehavior.hkx",b"Behaviors\\HLE01Behavior.hkx")):
        raw = helper("--actor-hkx",root+path)
        require(digest(raw)==sha and raw.count(old+b"\0")==1 and len(old)==len(new),"Unexpected "+path)
        files[root+path.replace("horse","hle01")] = raw.replace(old+b"\0",new+b"\0")
    if mode=="reference-private":
        files[PRIVATE] = helper("--graph-reference","root","isolated")
        files[PROBE_FILE] = helper("--graph-reference","child","isolated")
        hashes = REFERENCE_HASHES
    else:
        files[PRIVATE] = helper("--graph-fixture","branch-private" if mode=="branch-private" else "isolated")
        hashes = BRANCH_HASHES if mode=="branch-private" else ISOLATED_HASHES
    require({k:digest(v) for k,v in files.items()}==hashes,"Unexpected isolated assets")
    return files


def fixture():
    candidate = helper("--graph-fixture")
    require(digest(candidate)==FIXTURE,"Unexpected HorseBehavior fixture")
    return candidate


def describe(g, node):
    details = node["details"] or {}
    variables = g["variables"]
    lines = [details[k] for k in ("asset","reference") if details.get(k)]
    if binding := details.get("binding"):
        slots = ", ".join(map(str,binding["slots"])) or "none"
        lines.append(f'Character slots: {slots} | {binding["origin"] or "missing HKX"}')
    lines += [x["text"] for x in details.get("expressions") or []]
    for edge in details.get("edges",[]):
        i = edge["id"]
        event = g["events"][i] if 0<=i<len(g["events"]) else f"#{i}"
        start = "*" if edge["from"] is None else edge["from"]
        predicate = edge["predicate"] or ("other condition" if edge["condition"]>=0 else "")
        lines.append(f'{start} > {edge["to"]}  {event}  {predicate}'.rstrip())
    for b in node["bindings"] or []:
        i = b["variable"]
        if b["kind"] == 0 and 0 <= i < len(variables):
            lines.append(f'{b["member"]} <- {variables[i]["name"]}')
    return "\n".join(lines)


def project_index(project,loose,archives=()):
    manifest = json.loads(helper("--graph-project",str(project),*map(str,archives),
                                 request=json.dumps(loose).encode()))
    # Snapshot loose animations as well as the graph files. The cache's
    # event index may not cover a mod's clip or a shared animation directory.
    for slot in manifest["slots"]:
        key = slot["path"]
        if key in loose and key not in manifest["hashes"]:
            manifest["hashes"][key] = digest(Path(loose[key]).read_bytes())
            manifest["origins"][key] = loose[key]
    return manifest


def graph_actor(form,plugins,project):
    base = json.loads(helper("--graph-actor",form,*plugins))
    require(base["project"].casefold()==project.casefold() and
            base["project"].casefold() not in ("defaultmale","defaultfemale","firstperson") and
            base["projectPath"].startswith("meshes/actors/"),"NPC race uses "+base["projectPath"])
    local,master = base["form"].split(":")
    require(0<int(local,16)<=0xffffff and 0<len(master.encode())<44,"NPC does not fit the actor roster")
    return base


class Graph:
    def __init__(self, animation, smoke, base=None):
        events = animation.events
        self.base = base
        self.project = animation.project["Stem"]
        project = events.index["root"]+"/"+self.project.lower()+".hkx"
        require(not base or base["projectPath"]==project,"Race and animation project paths disagree")
        self.manifest = project_index(project,events.loose)
        self.files = self.manifest.pop("graphs")
        if smoke=="mount":
            from graph_lifetime import rider_contracts
            self.riders = rider_contracts()
        if smoke in SLOT_TRIALS:
            check_slots(self.manifest,self.files[0],reordered=smoke=="slots")
        self.loose = events.loose
        require(0 < len(self.files) <= 128,"Missing or oversized behavior index")
        for key,expected in self.manifest["hashes"].items():
            require(events.index["hashes"].get(key,expected)==expected,f"Changed project asset: {key}")
        self.smoke = smoke
        self.course = smoke in COURSES
        self.rebind = smoke in REBIND
        self.lifetime_probe = smoke in (*LIFETIME,*ISOLATED) and not self.course
        self.clock = (not base and self.project=="HorseProject" and not animation.loose and not events.loose and
                      self.files[0]["hash"]==STOCK)
        require(smoke not in ("step","private",*LIFETIME,*ISOLATED) or self.clock,"Trial requires stock HorseProject")

    def stage(self, session):
        # AnimationWriter stages its folder. References (including paired
        # clips) can also resolve to loose files outside that folder.
        assets = self.manifest["hashes"]
        for key,expected in assets.items():
            if key not in self.loose:
                continue
            dest = physical(GAME/"Data",key)
            if not dest.exists():
                dest.parent.mkdir(parents=True,exist_ok=True)
                with dest.open("xb") as out:
                    out.write(Path(self.loose[key]).read_bytes())
            require(digest(dest.read_bytes())==expected,"Project changed during staging: "+key)
        modes = {None:0,"horse":1,"slots":1,"slots-stock":1,"bear":2,"step":3,"lifetime":4,"replace":4,**dict.fromkeys(COLD,5),"private":6,
                 "stage":7,"swap":8,"rebind":8,"sync":9,"course":10,"blend":11,"angle":12,"camera":13,"world":14,"mount":15,
                 "branch-private":16,"reference-private":17,"cross-save":18,"brake":19}
        struct.pack_into("<I",session,GRAPH,modes[self.smoke])
        self.candidate = None
        if self.smoke in ISOLATED:
            assets = isolated_assets(self.smoke)
            self.assets = {k:digest(v) for k,v in assets.items()}
            if self.rebind:
                check_slots(self.manifest,self.files[0],reordered=False)
                assets[PRIVATE_CHARACTER] = swap_slots(assets[PRIVATE_CHARACTER])
                self.assets = REORDERED_HASHES
                require({k:digest(v) for k,v in assets.items()}==self.assets,"Unexpected private character")
            for name,raw in assets.items():
                path = GAME/"Data"/name
                path.parent.mkdir(parents=True,exist_ok=True)
                with path.open("xb") as file:
                    file.write(raw)
            staged = project_index("meshes/actors/horse/hle01project.hkx",
                                   {key:str(GAME/"Data"/key) for key in assets})
            candidate,*children = staged.pop("graphs")
            require(len(children)==int(self.smoke=="reference-private"),"Unexpected dependency count")
            if children:
                self.private_manifest = staged
                check_reference(staged,candidate,children[0],REFERENCE_HASHES)
            slots = self.manifest["slots"]
            if self.rebind:
                check_slots(staged,candidate,reordered=True,private=True)
                self.private_manifest = staged
                slots = [slots[1] | dict(index=0),slots[0] | dict(index=1),*slots[2:]]
            require(staged["entry"]==PRIVATE and staged["slots"]==slots and
                    staged["rig"]==self.manifest["rig"] and
                    staged["hashes"][staged["rig"]]==self.manifest["hashes"][staged["rig"]],
                    "Revision changed character bindings")
            require(candidate["hash"]==self.assets[PRIVATE] and all(candidate[k]==self.files[0][k]
                    for k in ("events","variables","eventFlags","properties")),
                    "Revision changed symbol layout")
            self.files.append(candidate)
            self.files.extend(children)
            if self.smoke=="mount":
                from graph_lifetime import paired_contract
                require(paired_contract(self.files[0])==paired_contract(candidate),"Changed paired asset")
        if self.smoke=="replace":
            path = GAME/"Data"/HORSE
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open("xb") as file:
                file.write(helper("--actor-hkx",HORSE))
            self.candidate = fixture()
        if self.clock and not self.smoke:
            (GAME/"hle-graph-clock.request").touch()
        self.write_index(GAME)

    def write_index(self,folder,*,files=None):
        if files is None: files=self.files
        with (folder/"hle-graph.bin").open("xb") as out:
            def number(i):
                out.write(struct.pack("<i",i))

            def text(s):
                raw = s.encode()
                require(len(raw)<=16384 and b"\0" not in raw,"Invalid graph string")
                number(len(raw))
                out.write(raw)

            number(len(files))
            for g in files:
                path = folder/"Data"/g["path"]
                if path.exists():
                    require(digest(path.read_bytes())==g["hash"],"Behavior changed during staging")
                nodes = {n["offset"]:n for n in g["nodes"]}
                text(g["path"])
                text(nodes[g["root"]]["name"])
                number(len(g["events"]))
                for name in g["events"]:
                    text(name)
                number(len(g["variables"]))
                for v in g["variables"]:
                    text(v["name"])
                    number(v["type"])
                number(len(nodes))
                for n in nodes.values():
                    number(n["offset"])
                    number(n["offset"]-g["data"])
                    text(n["name"])
                    text(n["type"])
                    text(describe(g,n))
                    states = (n["details"] or {}).get("states",[])
                    number(len(states))
                    for s in states:
                        number(s["id"])
                        text(s["name"])

    def decode(self,session):
        _,clock,total,dropped = struct.unpack_from("<4I",session,GRAPH)
        frames = [self.frame(session,i) for i in range(CAPACITY)
                  if struct.unpack_from("<I",session,GRAPH+16+i*GRAPH_STRIDE)[0]]
        signals = [self.signal(session,i) for i in range(min(total,16384))]
        return dict(project=self.project,manifest=self.manifest,builds=builds(),actors=[f"{v:08X}" for v in roster(session)],
                    files=self.files,frames=frames,signals=signals,clock=clock,dropped=dropped)

    def frame(self,session,i):
        at = GRAPH+16+i*GRAPH_STRIDE
        order,form,graph,step,draw,owner,count,words,omitted = GRAPH_FRAME.unpack_from(session,at)
        require(order and count<=128 and words<=256 and owner<=len(self.files),"Invalid graph frame")
        at += GRAPH_FRAME.size
        nodes = [dict(zip(("source","template","clone","id","kind","delta","value","time"),
                          GRAPH_NODE.unpack_from(session,at+j*GRAPH_NODE.size))) for j in range(count)]
        values = struct.unpack_from(f"<{words}I",session,at+128*GRAPH_NODE.size)
        return dict(order=order,seq=i,actor=f"{form:08X}",graph=graph,step=step,draw=draw,
                    owner=owner,omitted=omitted,nodes=nodes,words=list(values))

    def signal(self,session,i):
        row = GRAPH_SIGNAL.unpack_from(session,GRAPH_SIGNALS+i*GRAPH_SIGNAL.size)
        order,form,draw,kind,owner,clone,key,before,after,phase,weight,name = row
        require(order and 1<=kind<=len(SIGNALS) and owner<=len(self.files),"Invalid signal")
        if SIGNALS[kind-1]=="randomState":
            before,after=before & 0xffffffff,after & 0xffffffff
        return dict(order=order,actor=f"{form:08X}",draw=draw,kind=SIGNALS[kind-1],
                    owner=owner,clone=clone,key=key,before=before,after=after,phase=phase,weight=weight,
                    name=name.partition(b"\0")[0].decode("utf8","replace"))


def sources(trace):
    nodes = ((g,n) for g in trace["files"] for n in g["nodes"])
    return dict(enumerate(nodes,1))


def variables(trace,frame):
    if not frame["owner"]:
        return {}
    table = trace["files"][frame["owner"]-1]["variables"]
    result = {}
    for spec,bits in zip(table,frame["words"]):
        fmt = {0:"?",1:"b",2:"h",3:"i",4:"f"}.get(spec["type"])
        if fmt:
            result[spec["name"]] = struct.unpack_from("<"+fmt,struct.pack("<I",bits))[0]
    return result


def check_capture(trace):
    require(not trace["dropped"],"Graph signal capacity reached")
    orders = [r["order"] for r in trace["frames"]+trace["signals"]]
    require(sorted(orders)==list(range(1,trace["clock"]+1)),"Incomplete graph trace")
    index = sources(trace)
    for stop in trace["signals"]:
        if stop["kind"]=="retirement":
            require(1<=stop["key"]<=128 and not any(f["graph"]==stop["key"] and f["order"]>stop["order"]
                                                   for f in trace["frames"]),"Retired graph token reused")
    for f in trace["frames"]:
        for n in f["nodes"]:
            if not n["source"]:
                continue
            g,src = index[n["source"]]
            require(n["delta"]==src["offset"]-g["data"],"Template offset mismatch")
            if n["kind"]==1:
                require(src["type"]=="hkbStateMachine" and
                        n["value"] in {s["id"] for s in src["details"]["states"]},"Unknown machine state")
            elif n["kind"]==2 and (binding := (src["details"] or {}).get("binding")):
                # Only compare resolved slots. Missing files and unbound
                # generators remain visible for diagnosis in the inspector.
                if binding["slots"] and n["value"]>=0:
                    require(n["value"] in binding["slots"],
                            f'Clip binding mismatch: {g["path"]} +{src["offset"]:#x} '
                            f'{src["name"]} expected {binding["slots"]}, observed {n["value"]}')


def transitions(trace,frames,signals):
    """Look up the machine in the neighboring update, never by a session-wide clone map."""
    index = sources(trace)
    boundary = 0
    for event in sorted(signals,key=lambda s:s["order"]):
        if event["kind"]=="retirement":
            boundary = event["order"]
            yield f'{event["draw"]:4}  graph G{event["key"]} retired'
        if event["kind"]=="condition":
            yield f'{event["draw"]:4}  {event["name"]} = {bool(event["key"])}'
        if event["kind"]=="tracepoint":
            yield f'{event["draw"]:4}  trace stopped on {event["name"]} at step {event["after"]}'
        if event["kind"]!="event" or event["before"]==event["after"]:
            continue
        prior = max((f for f in frames if boundary<f["order"]<event["order"]),key=lambda f:f["order"],default=None)
        name = f'C{event["clone"]}'
        labels = {}
        for node in prior["nodes"] if prior else []:
            if node["kind"]!=1 or node["clone"]!=event["clone"] or not node["source"]:
                continue
            file,src = index[node["source"]]
            if not event["owner"] or file is not trace["files"][event["owner"]-1]:
                continue
            name = Path(file["path"]).name+" / "+src["name"]
            labels = {s["id"]:s["name"] for s in src["details"]["states"]}
        a,b = event["before"],event["after"]
        yield (f'{event["draw"]:4}  {event["name"] or "?"} #{event["key"]}  {name}  '
               f'{labels.get(a,"?")} [{a}] -> {labels.get(b,"?")} [{b}]')


def check_reference(manifest,root,child,hashes):
    names = root["events"].copy()
    names[0],names[46] = names[46],names[0]
    ref, = [n for n in root["nodes"] if n["type"]=="hkbBehaviorReferenceGenerator"]
    require(child["path"]==PROBE_FILE and child["hash"]==hashes[PROBE_FILE] and
            manifest["references"]==[dict(path=root["path"],offset=ref["offset"],target=PROBE_FILE)],
            "Unresolved nested reference")
    require(child["events"]==names and all(child[k]==root[k] for k in ("variables","properties","eventFlags")),
            "Missing child event remap")


def analyze(data,actor,frames,signals,smoke):
    trace = data["debug"]
    index = sources(trace)
    require(len(frames)>180 and len({f["graph"] for f in frames})==1 and
            all(f["owner"] and not f["omitted"] and f["words"] for f in frames),"Incomplete subject")

    def named(frame,name):
        return [n for n in frame["nodes"] if n["source"] and index[n["source"]][1]["name"]==name]

    def one(frame,name):
        hits = named(frame,name)
        require(len(hits)==1,f"Expected one {name} on draw {frame['draw']}")
        return hits[0]

    root = one(frames[20],"RootBehavior")
    file,machine = index[root["source"]]
    states = {s["id"]:s for s in machine["details"]["states"]}
    authored = {n["offset"]:n for n in file["nodes"]}
    attack = 22 if smoke=="bear" else 21
    require(states[attack]["enabled"],"Attack state disabled")
    changes = [s for s in signals if s["kind"]=="event" and s["clone"]==root["clone"] and
               attack in (s["before"],s["after"]) and s["before"]!=s["after"]]
    require([(s["before"],s["after"]) for s in changes]==[(0,attack),(attack,0)],"Unexpected root changes")
    enter,leave = changes
    resolved = []
    entry = "attackStart_Attack2"
    probed = smoke in PROBED or (smoke in ("branch","reference") and actor==trace["actors"][0])
    external = probed and smoke in ("reference","reference-private")
    target_id = 2 if probed else 1
    if smoke in ("swap","blend","rebind",*PROBED):
        if smoke!="blend":
            entry = "IdleChairSitting"
        added, = [e for e in machine["details"]["edges"] if e["id"]==132]
        stock, = [e for e in machine["details"]["edges"] if e["id"]==129]
        expected = REFERENCE_HASHES if external else BRANCH_HASHES if probed else ISOLATED_HASHES
        require(file["hash"]==expected[PRIVATE] and stock["nestedTo"]==1 and
                added==stock | dict(id=132,nestedTo=target_id),"Not the isolated transition")
    if smoke in COLD and actor==trace["actors"][0]:
        entry = "HLE_Attack2"
        require(file["hash"]==COLD[smoke] and len(file["events"])==142 and
                file["events"][141]==entry and file["events"][129]=="attackStart_Attack2",
                "Unexpected event table after addition")
        added, = [e for e in machine["details"]["edges"] if e["id"]==141]
        stock, = [e for e in machine["details"]["edges"] if e["id"]==129]
        require(added==stock | dict(id=141,nestedTo=target_id) and added["from"]==0 and stock["nestedTo"]==1,
                "Added transition diverged from stock")
    for event,name in zip(changes,(entry,"returnToDefault")):
        before = max((f for f in frames if f["order"]<event["order"]),key=lambda f:f["order"])
        after = min((f for f in frames if f["order"]>event["order"]),key=lambda f:f["order"])
        require(event["name"]==name and event["key"]==file["events"].index(name),"Wrong local event")
        for frame,side in ((before,"before"),(after,"after")):
            node = one(frame,"RootBehavior")
            require(node["clone"]==root["clone"] and node["value"]==event[side],"Dispatch/state mismatch")
        edges = [e for e in machine["details"]["edges"] if e["from"] in (None,event["before"]) and
                 e["to"]==event["after"] and e["id"]==event["key"]]
        require(len(edges)==1,"Ambiguous or missing authored transition")
        edge, = edges
        if edge["condition"]>=0:
            inputs = variables(trace,before)
            mirrored = inputs["bMirroredAttack"] and inputs["iCharacterSelector"]!=0
            expected = {"(bMirroredAttack == 0) || (iCharacterSelector == 0)":not mirrored,
                        "(bMirroredAttack == 1) && (iCharacterSelector != 0)":mirrored}
            actual = {s["name"]:bool(s["key"]) for s in signals if s["kind"]=="condition" and
                      s["owner"]==event["owner"] and before["order"]<s["order"]<event["order"]}
            require(actual==expected and actual[edge["predicate"]],"Predicate disagrees with inputs")
            reference = one(before,"QuadrupedBFR")
            parent,ref = index[reference["source"]]
            require(parent is trace["files"][before["owner"]-1] and parent is not file and
                    file["path"].endswith("/"+ref["details"]["reference"].replace("\\","/").lower()) and
                    any(s["kind"]=="event" and s["name"]==name and s["draw"]==event["draw"] and
                        s["owner"]==before["owner"] and s["key"]==parent["events"].index(name)
                        for s in signals),"Unresolved cross-file event")
        effect = authored[edge["effect"]]
        binding, = [b for b in effect["bindings"] if b["member"]=="duration" and b["kind"]==0]
        variable = file["variables"][binding["variable"]]["name"]
        duration = variables(trace,before)[variable]
        require(duration>0,"No effective duration")
        pair = []
        for side in ("before","after"):
            target = states[event[side]]["generator"]
            tokens = {n["template"] for f in frames for n in f["nodes"]
                      if n["source"] and index[n["source"]][0] is file and index[n["source"]][1]["offset"]==target}
            require(len(tokens)==1,"Missing or ambiguous state generator")
            pair.append(tokens.pop())
        weights = [s for s in signals if s["kind"]=="blend" and [s["before"],s["after"]]==pair
                   and s["order"]>event["order"] and s["draw"]<=event["draw"]+round(duration*60)+1]
        require(len(weights)>=3 and effect["details"]["curve"]==0,"Missing transition weights")
        for sample in weights:
            t = sample["phase"]
            require(sample["key"]==0 and 0<=t<=1 and abs(sample["weight"]-t*t*(3-2*t))<.00001,
                    "Engine weight diverges from smoothstep")
        require(all(abs((b["phase"]-a["phase"])*duration-1/60)<.00001 for a,b in zip(weights,weights[1:])),
                "Observed phase disagrees with bound duration")
        resolved.append(dict(draw=event["draw"],event=name,id=edge["id"],to=edge["to"],predicate=edge["predicate"],
                             effect=effect["name"],variable=variable,duration=round(duration,5),weights=len(weights)))

    active = [f for f in frames if enter["order"]<f["order"]<leave["order"]]
    require(len(active)>=30 and all(one(f,"RootBehavior")["value"]==attack for f in active),"Short attack")
    # A synchronous notification can land on either side of this draw's
    # graph update. Keep its actual draw for the debugger join, but count
    # clip steps from the last idle frame on this generation.
    baseline = enter["draw"]
    if smoke in ("stage","swap","blend","rebind","branch","reference",*PROBED,*SLOT_TRIALS):
        idle = max((f for f in frames if f["order"]<enter["order"]),key=lambda f:f["order"])
        baseline = idle["draw"]
        require(0<=enter["draw"]-baseline<=1 and all(
            f["draw"]==baseline+i and f["step"]==idle["step"]+i for i,f in enumerate(active,1)),
            "Discontinuous attack clock")
    redirected = smoke=="private"
    clip_name = "Attack1" if redirected else "Attack2"
    clip = one(active[len(active)//2],clip_name)
    clip_file = index[clip["source"]][0]
    require(clip["kind"]==2 and (clip_file is file)!=external,"Unexpected attack owner")
    child = authored[states[attack]["generator"]]["details"]["child"]
    if smoke!="bear":
        nested = one(active[10],"Attack1Behavior")
        require(index[nested["source"]][1]["offset"]==child and nested["value"]==(0 if redirected else target_id) and
                any(e["id"]==enter["key"] and e["nestedTo"]==target_id for e in machine["details"]["edges"]),
                "Wrong nested attack")
        if redirected:
            edges = [e for e in machine["details"]["edges"] if e["from"]==0]
            require(len(edges)==6 and edges[4]["id"]==129 and edges[4]["to"]==21 and
                    edges[4]["condition"]==-1 and edges[4]["flags"]==0x2100 and
                    edges[0]==edges[4] | dict(id=41,nestedTo=0),"Incompatible private edges")
        child, = [s["generator"] for s in authored[child]["details"]["states"] if s["id"]==nested["value"]]
        if external:
            ref = authored[child]
            require(ref["type"]=="hkbBehaviorReferenceGenerator" and ref["name"]=="HLE_ProbeRef" and
                    index[one(active[10],"HLE_ProbeRef")["source"]][1] is ref,
                    "Unresolved nested reference")
            check_reference(trace["privateManifest" if smoke in PROBED else "manifest"],file,clip_file,
                            REFERENCE_HASHES if smoke in PROBED else REFERENCE)
            authored = {n["offset"]:n for n in clip_file["nodes"]}
            child = clip_file["root"]
        if probed:
            wrapper = authored[child]
            modifier = authored[wrapper["details"]["modifier"]]
            require(wrapper["type"]=="hkbModifierGenerator" and wrapper["name"]=="HLE_ProbeMG" and
                    modifier["type"]=="BSEventEveryNEventsModifier" and modifier["name"]=="HLE_HitProbe" and
                    modifier["details"]==dict(enabled=True,input=25,output=0 if external else 46,every=1,minimum=1,random=False)
                    and file["events"][25]=="HitFrame" and file["events"][46]==PROBE_EVENT,
                    "Wrong nested event probe")
            child = wrapper["details"]["child"]
            require(all(one(f,"Attack1Behavior")["value"]==2 and
                        all(index[one(f,n["name"])["source"]][1] is n for n in (wrapper,modifier))
                        for f in active),"Inactive nested modifier")
        expected_slot = 0 if redirected or smoke in ("slots","rebind") else 1
        require(clip["value"]==expected_slot and variables(trace,active[10])["IsAttacking"] and
                not variables(trace,frames[-1])["IsAttacking"],"Attack activity mismatch")
        require(any(named(f,"Idle") for f in frames if f["order"]>leave["order"]),"Idle never resumed")
    else:
        require(clip["value"]==3 and leave["draw"]-enter["draw"]==56,"Unexpected bear clip or clock")
    require(index[clip["source"]][1]["offset"]==child,"Wrong authored clip")
    controls = [s for s in signals if s["kind"]=="control"]
    if smoke=="step" and actor==trace["actors"][0]:
        hit, = [s for s in signals if s["kind"]=="tracepoint"]
        require(hit["name"]=="HitFrame" and hit["key"]==0 and
                any(s["kind"]=="event" and s["name"]=="HitFrame" and s["draw"]==hit["draw"]-1
                    for s in signals),"Missing triggering HitFrame")
        require(len(controls)==20 and [s["draw"]-hit["draw"] for s in controls]==list(range(1,21)) and
                [i for i,s in enumerate(controls) if s["key"]]==[10],"Expected a single graph step")
        for s in controls:
            before = max((f for f in active if f["order"]<s["order"]),key=lambda f:f["order"])
            after = min((f for f in active if f["order"]>s["order"]),key=lambda f:f["order"])
            dt = s["phase"] if s["key"] else 0
            require(after["step"]==before["step"]+1 and s["weight"]==dt and abs(s["phase"]-1/60)<.00001
                    and s["clone"]==clip["clone"],"Invalid clock control")
            for name in ("Attack2","Attack1Behavior","RootBehavior"):
                require(abs(one(after,name)["time"]-one(before,name)["time"]-dt)<.00001,
                        "Unexpected step on "+name)
        require(leave["draw"]-enter["draw"]==80+len(controls)-1,"Clock did not resume cleanly")
    else:
        require(not controls,"Unexpected actor clock override")
        if smoke!="bear":
            require(leave["draw"]-baseline==(146 if redirected else 80),"Unexpected horse attack duration")
    if smoke in ("horse",*SLOT_TRIALS) and actor==trace["actors"][0]:
        stops = [s for s in signals if s["kind"]=="tracepoint"]
        require(sorted((s["key"],s["name"]) for s in stops)==[(0,"HitFrame"),(1,"IsAttacking"),(2,"Attack2")],
                "Missing event, variable or node breakpoint")
        for s in stops:
            expected = active[0]
            if s["key"]==0:
                hit = next(r for r in signals if r["kind"]=="event" and r["name"]=="HitFrame")
                expected = next(f for f in active if f["order"]>hit["order"])
            require(s["after"]==expected["step"],"Breakpoint did not select the first matching frame")
    clocks = {f["seq"]:f for f in data["animation"]["frames"] if f["actor"]==actor and f["clip"]==clip_name}
    for tag in ("HitFrame","returnToDefault"):
        receipts = [clocks[e["seq"]] for e in data["tags"] if e["seq"] in clocks and e["tag"]==tag]
        require(len(receipts)==1,"Expected one "+tag)
        receipt, = receipts
        trigger, = [s for s in receipt["sources"] if s["kind"]=="clone" and s["name"]==tag]
        threshold = trigger["time"]+(receipt["duration"] if trigger["relative"] else 0)
        require(-.00001<=receipt["local"]-threshold<=1/60+.00001,"Wrong receipt time")
    return dict(actor=actor,graph=frames[0]["graph"],path=file["path"],template=clip["template"],
                clone=clip["clone"],binding=clip["value"],edges=resolved,baseline=baseline)


def private_report(data):
    trace = data["debug"]
    first,peer = trace["actors"]
    require(first!=peer and len(trace["files"])==1 and trace["files"][0]["hash"]==STOCK,
            "Expected stock horse pair")
    edits = sorted((s for s in trace["signals"] if s["kind"]=="revision"),key=lambda s:s["order"])
    require([(e["actor"],e["key"],e["before"],e["after"],e["name"]) for e in edits]==[
        (first,129,1,0,"Private Attack1"),(first,129,1,1,"Rejected: stock Attack2")],
        "Expected private edge and rejected revision on subject only")
    results = []
    roots = []
    index = sources(trace)
    for actor in (first,peer):
        own = sorted((f for f in trace["frames"] if f["actor"]==actor),key=lambda f:f["order"])
        require(own and len({f["graph"] for f in own})==1 and
                all(b["draw"]==a["draw"]+1 and b["step"]==a["step"]+1 for a,b in zip(own,own[1:])),
                "Private preview interrupted graph")
        root = [n for f in own for n in f["nodes"] if n["source"] and index[n["source"]][1]["name"]=="RootBehavior"]
        require(len(root)==len(own) and len({n["clone"] for n in root})==1,"Root clone changed")
        roots.append(root[0])
        for i,(start,end) in enumerate(((0,230),(230,461))):
            part = [f for f in own if start<=f["draw"]<end]
            seq = {f["seq"] for f in part}
            signals = [s for s in trace["signals"] if s["actor"]==actor and start<=s["draw"]<end]
            if actor==first:
                e = edits[i]
                require(e["clone"]==root[0]["clone"] and any(s["kind"]=="event" and s["key"]==129 and
                        s["clone"]==e["clone"] and s["owner"]==e["owner"] and s["after"]==21 and
                        s["draw"]==e["draw"] and s["order"]>e["order"] for s in signals),"Unrelated revision")
            split = data | dict(tags=[e for e in data["tags"] if e["seq"] in seq])
            mode = "private" if actor==first and i==0 else "horse-control"
            results.append(analyze(split,actor,part,signals,mode))
    require(roots[0]["template"]==roots[1]["template"] and roots[0]["clone"]!=roots[1]["clone"] and
            results[0]["graph"]!=results[2]["graph"] and len({r["template"] for r in results[1:]})==1 and
            results[0]["template"]!=results[1]["template"] and
            all(b["edges"][0]["draw"]-a["edges"][0]["draw"]==30 for a,b in zip(results[:2],results[2:])),
            "Private graph isolation mismatch")
    print(first,"event 129 -> Attack1 once; invalid target -> stock Attack2;",peer,"Attack2 twice")
    return results


def report(data,smoke):
    trace = data["debug"]
    check_capture(trace)
    if smoke in SLOT_TRIALS:
        check_slots(trace["manifest"],trace["files"][0],reordered=smoke=="slots")
    if smoke=="private":
        return private_report(data)
    if smoke in COURSES:
        from graph_course import verify_course
        return verify_course(data,angled=smoke!="course",brake=smoke=="brake")
    if smoke in ("world","cross-save"):
        from graph_lifetime import check_world
        return check_world(data,cross=smoke=="cross-save")
    if smoke=="mount":
        from graph_lifetime import check_mount
        return check_mount(data)
    if smoke in ISOLATED:
        from graph_lifetime import isolated_report
        results = isolated_report(data,smoke!="stage",stock_input=smoke=="blend",rebind=smoke in REBIND,
                                  branch=smoke=="branch-private",reference=smoke=="reference-private")
        if smoke!="stage":
            from graph_sync import check_attack_onset, verify_sync
            transfer = smoke in ("sync","blend")
            check_attack_onset(trace,results,transfer=transfer)
            if transfer:
                verify_sync(data,results)
            if smoke in REBIND:
                check_slot_receipts(data,results)
            if smoke in PROBED:
                check_branch(data,results,1)
            if smoke=="camera":
                from graph_lifetime import check_camera
                check_camera(trace,results)
        return results
    if smoke in LIFETIME:
        from graph_lifetime import report as lifetime_report
        return lifetime_report(data,smoke=="replace")
    results = []
    for actor in trace["actors"]:
        frames = [f for f in trace["frames"] if f["actor"]==actor]
        signals = [s for s in trace["signals"] if s["actor"]==actor]
        print(actor,len(frames),"frames",len(signals),"signals",
              sum(bool(n["source"]) for f in frames for n in f["nodes"]),"resolved")
        if smoke:
            results.append(analyze(data,actor,frames,signals,smoke))
            print(results[-1])
        else:
            for line in transitions(trace,frames,signals):
                print(line)
    if smoke:
        a,b = results
        require(a["actor"]!=b["actor"] and a["graph"]!=b["graph"] and
                (a["template"]!=b["template"])==(smoke=="reference") and
                a["clone"]!=b["clone"] and b["edges"][0]["draw"]-a["edges"][0]["draw"]==(3 if smoke=="bear" else 30),
                "Actor isolation or template sharing mismatch")
    if smoke in ("branch","reference"):
        check_branch(data,results,0)
    if smoke in SLOT_TRIALS:
        check_slot_receipts(data,results)
    return results


def check_branch(data,results,edited):
    check_slot_receipts(data,results)
    d = data["debug"]
    expected = results[edited]
    frames = {f["seq"]:f for f in d["frames"]}
    index = sources(d)
    start = expected["baseline"]
    leave = expected["edges"][1]
    require(leave["draw"]==start+80 and leave["duration"]==.2 and leave["weights"]==12,
            "Unexpected exit blend")
    # State 0 is visible while the outgoing branch still contributes.
    seen = []
    for frame in frames.values():
        nodes = [index[n["source"]][1]["name"] for n in frame["nodes"] if n["source"]]
        if "HLE_ProbeMG" in nodes or "HLE_HitProbe" in nodes:
            require(frame["actor"]==expected["actor"] and frame["graph"]==expected["graph"] and
                    all(nodes.count(n)==1 for n in ("HLE_ProbeMG","HLE_HitProbe","Attack1Behavior","Attack2")),
                    "Probe leaked or detached from child")
            seen.append(frame["draw"]-start)
    require(sorted(seen)==list(range(1,80+leave["weights"])),"Probe lifetime differs from outgoing blend")
    tags = [t for t in data["tags"] if t["tag"].casefold()==PROBE_EVENT.casefold()]
    require(len(tags)==1 and tags[0]["actor"]==expected["actor"] and
            frames[tags[0]["seq"]]["graph"]==expected["graph"] and
            frames[tags[0]["seq"]]["draw"]==start+34,
            "Expected one probe receipt on the edited HitFrame")
    sent = [s for s in d["signals"] if s["kind"]=="event" and s["name"]==PROBE_EVENT]
    hit = [s for s in d["signals"] if s["kind"]=="event" and s["name"]=="HitFrame" and
           s["actor"]==expected["actor"] and s["draw"]==start+34]
    require(hit and sent and all(s["actor"]==expected["actor"] and s["draw"]==start+34 and
            s["key"]==46 and s["order"]>max(h["order"] for h in hit) for s in sent),
            "Probe did not follow HitFrame")
    print(expected["actor"],"nested 2 → HitFrame →",PROBE_EVENT,"once at +34")


def check_slot_receipts(data,results):
    from graph_sync import check_events
    debug = data["debug"]
    frames = {f["seq"]:f for f in debug["frames"]}
    index = sources(debug)
    counts = []
    for r in results:
        clips = [c for c in data["animation"]["frames"] if c["actor"]==r["actor"] and
                 c["seq"] in frames and frames[c["seq"]]["graph"]==r["graph"] and c["clip"]=="Attack2"
                 and 1<=frames[c["seq"]]["draw"]-r["baseline"]<=80]
        require(sorted(frames[c["seq"]]["draw"]-r["baseline"] for c in clips)==list(range(1,81)),
                "Missing live Attack2 control")
        for c in clips:
            frame = frames[c["seq"]]
            nodes = [n for n in frame["nodes"] if n["kind"]==2 and n["source"] and
                     index[n["source"]][1]["name"]=="Attack2"]
            require(frame["actor"]==r["actor"] and len(nodes)==1 and
                    nodes[0]["value"]==c["binding"]==r["binding"] and not c["truncated"] and
                    abs(c["duration"]-80/60)<1e-5,"Wrong live Attack2 control")
        counts.append(len(clips))
    check_events(data,results)
    print("Attack2 bindings:",[r["binding"] for r in results],"live samples:",counts)


def trial(args,capture):
    name = "graph-"+(args.graph_smoke or args.project)
    if not args.offline:
        base = graph_actor(args.actor_base,args.graph_plugin,args.project) if args.actor_base else None
        with TemporaryDirectory(dir=OUT) as temp:
            root = Path(temp)
            if args.graph_smoke in COLD:
                target = root/"Data"/HORSE
                target.parent.mkdir(parents=True)
                if args.graph_smoke=="reference":
                    candidate = helper("--graph-reference","root")
                    child = helper("--graph-reference","child")
                    require(digest(child)==REFERENCE[PROBE_FILE],"Wrong referenced behavior")
                    (root/"Data"/PROBE_FILE).write_bytes(child)
                else:
                    candidate = helper("--graph-fixture","branch") if args.graph_smoke=="branch" else fixture()
                require(digest(candidate)==COLD[args.graph_smoke],"Wrong cold fixture")
                target.write_bytes(candidate)
            if args.graph_smoke=="slots":
                raw = helper("--actor-hkx",CHARACTER)
                require(digest(raw)==STOCK_CHARACTER,"Unexpected stock character")
                target = root/"Data"/CHARACTER
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(swap_slots(raw))
            animation = AnimationWriter(root/"Data" if args.graph_smoke else EXE.parent/"Data",
                                        root/"history",args.project)
            capture(args,name,animation=animation,graph=Graph(animation,args.graph_smoke,base))
    data = json.loads((OUT/(name+".json")).read_text())
    if args.graph_smoke in COURSES:
        data["queries"] = [json.loads(line) for line in (OUT/(name+".jsonl")).read_text().splitlines()]
    if args.graph_smoke in (*SLOT_TRIALS,"branch","reference"):
        samples = [json.loads(line) for line in (OUT/(name+".jsonl")).read_text().splitlines()]
        forms = {r["seq"]:r["form"] for r in samples+data["graphOnly"]}
        require(len(forms)==len(samples)+len(data["graphOnly"]) and
                all(forms.get(f["seq"])==f["actor"] for f in data["debug"]["frames"]),
                "Wrong motion capture for character test")
        for tag in data["tags"]:
            tag["actor"] = forms[tag["seq"]]
    if not args.graph_smoke and "manifest" in data["debug"]:
        debug = data["debug"]
        roots = {f["actor"] for f in debug["frames"] if f["owner"] and
                 debug["files"][f["owner"]-1]["path"]==debug["manifest"]["entry"]}
        require(len(set(debug["actors"]))==2 and set(debug["actors"])<=roots,
                "Both actors must load the selected root. Check active plugins, loose assets and cache.")
    report(data,args.graph_smoke)


def inventory():
    plan = json.loads((OUT/"projects.json").read_bytes())
    projects = {}
    with TemporaryDirectory(dir=OUT) as folder:
        root = Path(folder)
        for project in plan["projects"]:
            stem = project["name"]
            if stem in ("DefaultMale","DefaultFemale","FirstPerson"):
                continue
            animation = AnimationWriter(root/"Data",root/stem,stem)
            graph = Graph(animation,None)
            graph.write_index(root/stem)
            files = {f["path"]:f["hash"] for f in graph.files}
            bindings = [n["details"]["binding"] for f in graph.files for n in f["nodes"]
                        if n["type"]=="hkbClipGenerator"]
            projects[stem] = dict(project=graph.manifest["project"],entry=graph.manifest["entry"],
                                  files=files,nodes=sum(len(f["nodes"]) for f in graph.files),
                                  clips=len(bindings),missing=sum(not b["origin"] for b in bindings),
                                  unbound=sum(not b["slots"] for b in bindings),
                                  ambiguous=sum(len(b["slots"])>1 for b in bindings),
                                  variables=max(len(f["variables"]) for f in graph.files),
                                  bytes=(root/stem/"hle-graph.bin").stat().st_size)
    require(len(projects)==46,"Incomplete graph inventory")
    (OUT/"graph-coverage.json").write_text(json.dumps(dict(builds=builds(),projects=projects),indent=2))
    print(len(projects),"projects,",len({p for g in projects.values() for p in g["files"]}),"behavior files")
    print("Character bindings:",{key:sum(g[key] for g in projects.values())
                                 for key in ("clips","missing","unbound","ambiguous")})


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-hkx",help="Data-relative project path, e.g. meshes/actors/canine/wolfproject.hkx")
    parser.add_argument("--data",type=Path,help="resolved loose Data directory, defaults to installed Data")
    parser.add_argument("--bsa",type=Path,action="append",default=[],help="extra animation archive, in load order")
    args = parser.parse_args()
    if args.project_hkx:
        data = args.data or EXE.parent/"Data"
        if not data.is_dir():
            parser.error(f"Missing Data directory: {data}")
        try:
            print(json.dumps(project_index(args.project_hkx,overrides(data),args.bsa),indent=2))
        except (RuntimeError,OSError) as exc:
            parser.error(str(exc))
    elif args.data or args.bsa:
        parser.error("--data and --bsa require --project-hkx")
    else:
        inventory()
