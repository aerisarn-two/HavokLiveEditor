"""Stage one AnimationSetData project and verify the inspector's observations."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import math
from pathlib import Path
import struct
from tempfile import TemporaryDirectory

from animation_write import AnimationWriter, text
from preview import GAME, OUT, REPLAY, SET_REQUEST, SET_SAVE
from projects import interpolate
from set_probe import ATTACK, CHICKEN, select_set
from speed_write import CacheWriter, existing, helper, rollback
from verify import EXE, require


def target(data):
    meshes = existing(data, "meshes")
    split = existing(meshes, "animationsetdata")
    require(not split.exists() or not any(p.suffix.lower() == ".txt" for p in split.rglob("*")),
            "Split AnimationSetData precedence not verified")
    return existing(meshes, "animationsetdatasinglefile.txt")


def ranges(s):
    return ", ".join(f'{v["Name"]} {v["Min"]}..{v["Max"]}' for v in s["variables"]) or "None"


class SetSource(CacheWriter):
    resolve = staticmethod(target)
    archive = "--set-bytes"
    label = "AnimationSetData"

    def inventory(self, project):
        index = json.loads(helper("--set-file-index", str(self.source),project))
        require(index["sha256"] == self.hash, "SetData snapshot mismatch")
        sets, = [v for k,v in index["projects"].items() if k.casefold() == project.casefold()]
        self.project, self.sets = project, sets
        return sets

    def save(self, request):
        state, revision, actor, hands, disk, loaded, attack, old, value, _, *labels = SET_REQUEST.unpack(request)
        require(state==2 and revision==self.revision==0 and actor and disk<len(self.sets) and
                old in (0,1) and value==1-old, "Stale or invalid SetData request")
        s = self.sets[disk]
        require(s["runtime"]==loaded and attack<len(s["attacks"]), "Unknown set or attack")
        a = s["attacks"][attack]
        require([v.partition(b"\0")[0].decode("ascii") for v in labels]==
                [self.project,s["name"],a["EventName"],ranges(s)] and a["MovingAttack"]==old,
                "Changed project, hand ranges or attack")
        patch = dict(Sha256=self.hash, Project=self.project, Disk=disk, Loaded=loaded, File=s["name"],
                     Ranges=s["variables"], Hands=hands, Attack=attack, Event=a["EventName"],
                     Clips=a["Clips"], Old=old, Value=value)
        self.commit(patch, ["--patch-set", str(self.source)])
        return f"Saved shared MovingAttack = {value}"

    def serve(self, session, smoke=False):
        require(not smoke or self.data.resolve() != (EXE.parent/"Data").resolve(),
                "Automated saves require disposable Data")
        struct.pack_into("<I",session,SET_SAVE+36,int(smoke))
        return self.serve_one(session, SET_SAVE, SET_REQUEST)

    def stage_project(self, animation):
        project = animation.project["Stem"]
        sets = self.inventory(project)
        clips = {c["Name"].casefold():(i,c) for i,c in enumerate(animation.clips)}
        require(len(clips) == len(animation.clips), "Ambiguous clip names")
        self.stage()
        with (GAME/"hle-sets.bin").open("xb") as out:
            out.write(struct.pack("<4s32sII", b"SET2", text(project,32), self.loose, len(sets)))
            for s in sets:
                swaps = ", ".join(s["events"]) or "(base)"
                conditions = ranges(s)
                out.write(struct.pack("<128s1024s512siII", text(s["name"],128), text(swaps,1024),
                                      text(conditions,512), s["runtime"] if s["runtime"] is not None else -1,
                                      s["files"], len(s["attacks"])))
                for resource in s["resources"]:
                    out.write(struct.pack("<3I",*map(int,resource)))
                for a in s["attacks"]:
                    names = a["Clips"]
                    first = names[0] if names else ""
                    i,c = clips.get(first.casefold(), (-1,None))
                    time = reach = -1.
                    if c:
                        time = next((e["Time"] for e in c["Events"] if e["Name"].casefold() == "hitframe"), -1.)
                        move = animation.moves.get(c["CacheIndex"])
                        if time >= 0 and move:
                            reach = math.hypot(*interpolate(move["XYZ"],time,False))
                    out.write(struct.pack("<128s128s512siIff", text(a["EventName"],128),
                                          text(first,128) if first else b"", text(", ".join(names) or "(none)",512),
                                          i, a["MovingAttack"] > 0, time, reach))
        return dict(sha256=self.hash, loose=self.loose, sets=sets)


@contextmanager
def trial(mode):
    """Exercise direct first-loose save, independent reload and rollback only in temporary Data."""
    with TemporaryDirectory(dir=OUT) as tmp:
        root = Path(tmp)
        data = root/"Data"
        initial = SetSource(data,root/"before")
        try:
            if mode != "stock":
                initial.commit(dict(fixture=mode), ["--set-test-patch",str(initial.source),mode])
            source = SetSource(data,root/"reload")
            require(source.hash == initial.hash and source.source.read_bytes() == helper("--set-fixture",mode),
                    "Loose SetData reload differs from fixture")
            yield source, AnimationWriter(data,root/"animation","HorseProject")
        finally:
            journal = initial.history/"1.json"
            if journal.exists():
                rollback(data,journal,resolve=target,archive=initial.archive)
            require(not target(data).exists(), "SetData rollback failed")


def observations():
    lines = (GAME/"hle-sets.tsv").read_text().splitlines()
    require(lines and lines[0].startswith("project\t"), "Missing SetData observations")
    return dict(observed=[s.split("\t") for s in lines],
                dll=hashlib.sha256((OUT/"native/HavokLiveEditor.dll").read_bytes()).hexdigest(),
                replay=hashlib.sha256(REPLAY.read_bytes()).hexdigest())


def replay_requests(manifest):
    """Re-evaluate selector inputs before applying any caller-specific fallback."""
    lines = manifest["observed"]
    disk = manifest["sets"]
    loaded = [s for s in disk if s["runtime"] is not None]
    require(lines[0][2:4]==[str(len(disk)),str(len(loaded))] and lines[0][-1]=="0" and
            [s["runtime"] for s in loaded]==list(range(len(loaded))), "Incomplete SetData capture")
    count = 0
    for r in lines:
        if r[0]!="request":
            continue
        _, actor, draw, result, event, inputs = r
        supplied, reads = {}, {}
        for field in inputs.split(", ") if inputs else ():
            name, value = field.rsplit("=",1)
            source = reads if name.startswith("graph:") else supplied
            source[name.removeprefix("graph:")] = None if value=="unreadable" else int(value)
        expected = select_set(loaded,event,supplied,reads if int(actor) else None)
        require(int(result)==(-1 if expected is None else expected),
                f"Set selection mismatch at draw {draw}: {r}, expected {expected}")
        count += 1
    print(lines[0][1], "replayed requests",count,"disk",len(disk),"loaded",len(loaded))


def verify_trial(name, mode, editing=False):
    data = json.loads((OUT/(name+".json")).read_bytes())
    manifest = data["sets"]
    replay_requests(manifest)
    lines = manifest["observed"]
    sets = manifest["sets"]
    require(manifest["sha256"] == hashlib.sha256(helper("--set-fixture",mode)).hexdigest() and
            manifest["loose"] == (mode!="stock"), "Wrong SetData revision")
    require(lines[0] == ["project","HorseProject",str(len(sets)),str(len(sets)),"1","0"] and
            ["fallback",*map(str,CHICKEN)] in lines,
            "Incomplete runtime index")
    horses = {int(form,16) for form,a in data["roster"].items() if a["project"]=="HorseProject"}
    combat = mode in ("stock","moving")
    require(len(horses)==(1 if combat and not editing else 2) and 0 not in horses, "Incomplete actor roster")
    owner = {"split":-1,"paired":1,"hands":1}.get(mode,0)
    graph = {"split":1,"paired":2}.get(mode,-1)
    queued = -1 if len(sets)==1 else 1
    requests = [r for r in lines if r[0]=="request" and r[4]=="combatStanceStart"]
    require(any(r[1]=="0" and int(r[3])==queued and "iLeftHandType=0" in r[5] and
                "iRightHandType=0" in r[5] for r in requests), "Missing queued Draw")
    for form in horses:
        mapped = [r for r in lines if r[0]=="race" and int(r[1])==form]
        require(mapped and all(r[3:]==["0",str(owner)] for r in mapped), "Wrong race map owner")
        require(any(int(r[1])==form and int(r[3])==graph and
                    ("graph:iLeftHandType=unreadable" in r[5]) == (mode in ("hands","paired"))
                    for r in requests), "Wrong actor Draw or missing variable read")
    attack_id = list(map(str,ATTACK))
    expect_ids = {"split":[1], "hands":[1], "paired":[1,2], "omit":[]}.get(mode,[0])
    require([s["disk"] for s in sets if attack_id in s["resources"]]==expect_ids,
            "Wrong Attack2 membership")
    frames = {f["seq"]:f for f in data["animation"]["frames"] if f["clip"]=="Attack2" and f["binding"]==1}
    bindings = [r for r in lines if r[0]=="binding" and int(r[2]) in frames]
    require(len(bindings)==len(frames) and all(r[3]=="1" and r[4:]==attack_id and
            int(r[1])==int(frames[int(r[2])]["actor"],16) for r in bindings), "Wrong Attack2 binding ID")
    hits = {int(frames[t["seq"]]["actor"],16) for t in data["tags"]
            if t["tag"]=="HitFrame" and t["seq"] in frames}
    ai = [r for r in lines if r[0]=="ai" and int(r[1]) in horses]
    if combat:
        require(any(r[5:7]==["1","2"] for r in ai) and any(r[5:7]==["0","0"] for r in ai),
                "Missing AI build or reuse")
        predictions = [r for r in lines if r[0]=="candidate" and int(r[1]) in horses and r[3]=="attackStart_Attack2"]
        def expected(p):
            return -1 if mode=="moving" or (editing and int(p[9]) in (1,3)) else 126.81317
        require(len(predictions)==len(ai) and all(r[1:3]==p[1:3] and p[3:5]==["0","0"] and
                int(r[8])==(int(p[6])>0) and math.dist(list(map(float,r[4:8])),
                [.566667,.566667,expected(p),126.81317])<.0001 for r,p in zip(predictions,ai)), "Wrong observed impact")
    else:
        require(not ai, "Graph replay should not imply AI selection")
        require(hits==horses,"Missing actual Attack2 binding or event")
    print(mode, "race",owner,"queue",queued,"graph",graph,"AI observations",len(ai),
          "Attack2 frames",len(frames),"actors receiving HitFrame on Attack2",len(hits))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description="Restore a journaled AnimationSetData revision.")
    parser.add_argument("--rollback",type=Path,required=True,metavar="JOURNAL")
    args = parser.parse_args()
    rollback(EXE.parent/"Data",args.rollback,resolve=target,archive=SetSource.archive)
    print("Restored AnimationSetData from",args.rollback)
