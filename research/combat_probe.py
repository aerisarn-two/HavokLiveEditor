"""Observe AI melee prediction and actual graph events in disposable QASmoke."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import struct
from tempfile import TemporaryDirectory

from animation_write import AnimationWriter, FIELDS
from contact import decode, stage_curves
from creatures import select
from preview import ACTOR, ANIM_REQUEST, CONTACT, OUT, REPLAY, ROSTER, TRIAL, sandbox
from projects import interpolate
from set_probe import fixture
from speed import test_cell
from verify import check_ledger, observe, require


EVENT = "attackStart_Attack2"


def trace(va, command, pointer, session, mode):
    refresh = mode == "refresh"
    def reg(name):
        return int(command(f"print ${name}").strip(), 16)

    def word(address):
        return pointer(address) & 0xffffffff

    def text(address):
        p = pointer(address)
        return command(f"x/s {p:#x}").strip() if p else ""

    def floats(address, count):
        raw = command(f"x/{count}x {address:#x}")
        values = [int(x, 16) for line in raw.splitlines()
                  for x in re.findall(r"\b[0-9a-f]{8}\b", line.rpartition(":")[2])]
        require(len(values) == count, raw)
        return struct.unpack(f"<{count}f", struct.pack(f"<{count}I", *values))

    def write(address, bits):
        require(not command(f"set *(int*){address:#x} = {bits:#x}").strip() and word(address) == bits,
                "Failed to set test field")

    probes = {}
    def watch(label, key, offset=0):
        bp = re.search(r"Breakpoint (\d+) at ", command(f"break *{va[key]+offset:#x}"))
        require(bp, f"Cannot watch {label}")
        probes[bp[1]] = label

    watch("start", 38561, 0x47b)  # AL, RDI actor, RSI target
    watch("build", 49176)
    watch("key", 49177, 0xae)
    watch("array", 49177, 0xc4)
    watch("sample", 27400)
    watch("store", 49177, 0x2e8)
    watch("check", 49170, 0x409)  # immediately after 49171
    watch("send", 49170, 0x43a)
    watch("end", 50790)
    if refresh:
        watch("after", 49170, 0x15b)
    if mode == "moving":
        watch("speed", 49171, 0x16a)  # after 37957, before speed * time
    source = owner = candidate2 = None
    phase = 0
    records = []
    seen = set()
    for _ in range(600):
        response = command("cont", 90)
        bp = re.search(r"Stopped on breakpoint (\d+) at ", response)
        require(bp and bp[1] in probes, response[-500:])
        label = probes[bp[1]]
        if label == "end":
            if session[CONTACT+4]:
                return records
            continue
        row = dict(stop=label, draw=TRIAL.unpack_from(session, CONTACT)[3],
                   seq=struct.unpack_from("<I", session, 8)[0])
        if label == "start":
            row.update(actor=word(reg("rdi")+0x14), player=reg("rsi") == pointer(va[403521]),
                       success=bool(reg("rax") & 255), position=floats(reg("rdi")+0x54,3),
                       target=floats(reg("rsi")+0x54,3) if reg("rsi") else None,
                       victim=word(reg("rsi")+0x14) if reg("rsi") else 0)
        elif label == "speed":
            candidate = reg("r12")
            row.update(actor=word(reg("rdi")+0x14), event=text(pointer(candidate)+16),
                       reach=floats(candidate+0x20,1)[0])
        elif label == "cached":
            require(pointer(reg("rsp")) == va[27400]+0x7d and reg("rdx") == va[400294] and
                    text(reg("r9")) == "HitFrame", "Unexpected cache lookup")
            source = reg("r9")+8
            row.update(address=source, time=floats(source,1)[0])
            command(f"delete break {bp[1]}")
        else:
            ctx = reg("rcx" if label == "build" else "r13" if label in ("check", "send", "after") else "rdi")
            row.update(context=ctx, key=word(ctx+12), array=pointer(ctx+16),
                       factor=floats(ctx+0x34, 1)[0], kind=word(ctx+4))
            if label == "key":
                row.update(actor=word(reg("rsi")+0x14), newKey=reg("rax") & 0xffffffff)
                if refresh and owner and phase < 4 and row["actor"] == owner[2]:
                    require((ctx,row["array"],row["actor"]) == owner and row["key"] == row["newKey"] == 0
                            and text(pointer(candidate2)+16) == EVENT and text(source-8) == "HitFrame",
                            "Changed AI context")
                    phase += 1
                    row["phase"] = phase
                    if phase == 1:
                        require(abs(floats(source,1)[0]-.566667) < .00001, "Unexpected stock time")
                        write(source, struct.unpack("<I",struct.pack("<f",.9))[0])
                    # Invalidate the cached comparison fields only, never the actor's equipment/map.
                    if phase in (2,4):
                        write(ctx+12,0xffffffff)
                    if phase in (3,4):
                        write(ctx+16,0)
                        write(ctx+20,0)
                    row.update(testKey=word(ctx+12), testArray=pointer(ctx+16))
            elif label == "after":
                if not owner or owner[0] != ctx:
                    continue
                require(candidate2 and text(pointer(candidate2)+16) == EVENT,
                        "Unexpected post-refresh candidate")
                row.update(phase=phase, source=floats(source,1)[0], maximum=floats(ctx+0x30,1)[0],
                           reach=floats(candidate2+0x20,1)[0], time=floats(candidate2+0x24,1)[0])
                if phase == 3:
                    require(not row["array"], "Unexpected remap on unchanged key")
                    write(ctx+16,owner[1] & 0xffffffff)
                    write(ctx+20,owner[1] >> 32)
                if phase == 4:
                    command(f"delete break {bp[1]}")
            elif label == "array":
                row.update(newArray=reg("rax"))
            elif label == "sample":
                require(pointer(reg("rsp")) == va[49177]+0x215, "Unexpected attack sampler caller")
                row.update(project=text(reg("rcx")), clip=text(reg("rdx")),
                           event=text(reg("rsi")), moving=bool(word(reg("rsi")+16) & 255))
                if refresh and row["event"] == EVENT and row["project"] == "HorseProject" and not source:
                    require(row["project"] == "HorseProject" and row["clip"] == "Attack2", "Unexpected clip")
                    watch("cached", 32577, 0x25)
            elif label in ("store", "check", "send"):
                candidate = reg("rbx")
                data = floats(candidate+8, 8)
                row.update(event=text(pointer(candidate)+16), hit=data[:3], end=data[3:6],
                           reach=data[6], time=data[7])
                if label != "store":
                    row.update(success=bool(reg("rax") & 255), actor=word(reg("r15")+0x14))
                elif refresh and row["event"] == EVENT and not owner:
                    require(source and row["array"] and row["key"] == 0 and
                            abs(row["time"]-.566667) < .00001, "Missing stock prediction")
                    candidate2 = candidate
                    owner = (ctx,row["array"],ACTOR.unpack_from(session,ROSTER)[0])
        if label not in seen:
            command("bt")
            seen.add(label)
            print(row, flush=True)
        records.append(row)
    raise RuntimeError("Too many combat stops")


def capture(project, mode, name, base=None, inspector=False):
    loose = mode in ("cache", "moving")
    with sandbox() as session, test_cell(loose=loose, cell="QASmoke", gait=True), TemporaryDirectory(dir=OUT) as tmp:
        root = Path(tmp)
        data = root/"Data"
        writer = AnimationWriter(data, root/"original", project)
        if mode == "cache":
            i, = [i for i, c in enumerate(writer.clips) if c["Name"] == "Attack2"]
            j, = [j for j, e in enumerate(writer.clips[i]["Events"]) if e["Name"] == "HitFrame"]
            writer.save(ANIM_REQUEST.pack(2, 0, i, FIELDS.index("EventCache"), j,
                                          writer.clips[i]["Events"][j]["Time"], .9))
            writer = AnimationWriter(data, root/"patched", project)
        writer.stage(7)
        plan = stage_curves()
        pool = plan["candidates"] if base else select(plan)
        actor, = [a for a in pool if a["project"] == project and (not base or a["id"] == base)]
        prey, = [a for a in select(plan) if a["project"] == "DeerProject"]
        struct.pack_into("<I", session, CONTACT, 7)
        struct.pack_into("<I", session, CONTACT+TRIAL.size-4, 2436)
        for i, subject in enumerate((actor,prey)):
            local, master = subject["form"].split(":")
            ACTOR.pack_into(session, ROSTER+i*ACTOR.size, int(local, 16), master.encode())
        report = dict(project=project, mode=mode, base=actor["id"], cache=writer.hash,
                      sets=fixture("moving" if mode == "moving" else "stock"),
                      dll=hashlib.sha256((OUT/"native/HavokLiveEditor.dll").read_bytes()).hexdigest(),
                      replay=hashlib.sha256(REPLAY.read_bytes()).hexdigest())
        if inspector:
            from set_inspector import SetSource, observations
            source = SetSource(data,root/"sets")
            source.stage_project(writer)
        observe(check_ledger(), lambda *args: report.update(records=trace(*args, session, mode)),
                log_name=name+".log")
        if inspector:
            report.update(observations())
        rows, result = decode(session)
        form = ACTOR.unpack_from(session, ROSTER)[0]
        frames = {f["seq"]:f for f in writer.frames(session) if f["actor"] == f"{form:08X}"}
        actor_rows = {r["seq"]:r for r in rows if r["form"] == f"{form:08X}"}
        events = [dict(t, frame=frames.get(t["seq"]), motion=actor_rows[t["seq"]]["frame"])
                  for t in result["tags"] if t["seq"] in actor_rows]
        report.update(form=form, prey=ACTOR.unpack_from(session,ROSTER+ACTOR.size)[0],
                      events=events, draws=result["draws"], watched=len(frames))
        (OUT/(name+".json")).write_text(json.dumps(report, indent=2, allow_nan=False))
        print("Actor", hex(form), "HitFrames", [e["seq"] for e in events if e["tag"] == "HitFrame"],
              "watched", len(frames))


def verify(name):
    data = json.loads((OUT/(name+".json")).read_bytes())
    actor = data["form"]
    mode = data["mode"]
    records = data["records"]
    starts = [r for r in records if r["stop"] == "start" and r["actor"] == actor
              and r["victim"] == data["prey"] and r["success"]]
    require(starts and actor and data["prey"], "Missing combat pair")
    keys = [r for r in records if r["stop"] == "key" and r["actor"] == actor]
    contexts = {r["context"] for r in keys}
    require(contexts, "No melee context")
    own = [r for r in records if r.get("context") in contexts]
    checks = [r for r in own if r["stop"] == "check"]
    sent = [r for r in own if r["stop"] == "send" and r["success"]]
    print("Distance", math.dist(starts[0]["position"],starts[0]["target"]),
          "keys", len(keys), "checks", len(checks), "sent", [r["event"] for r in sent])
    if data["project"] != "HorseProject":
        return
    horse, = [p for p in json.loads((OUT/"projects.json").read_bytes())["projects"] if p["name"] == "HorseProject"]
    attacks = {c:m["xyz"] for m in horse["motions"] for c in m["names"] if c in ("Attack1","Attack2")}
    stores = [r for r in own if r["stop"] == "store"]
    require({r["event"] for r in stores} == {"attackStart_"+c for c in attacks}, "Missing attack prediction")
    samples = [r for r in own if r["stop"] == "sample"]
    require(len(samples) == len(stores) and all(
        s["context"] == r["context"] and s["array"] == r["array"] and s["project"] == "HorseProject" and
        s["event"] == r["event"] == "attackStart_"+s["clip"] and
        s["moving"] == (mode == "moving" and s["event"] == EVENT)
        for s,r in zip(samples,stores)), "Wrong SetData mapping")
    if mode == "refresh":
        after = [r for r in own if r["stop"] == "after"]
        controls = [r for r in keys if "phase" in r]
        require([r["phase"] for r in after] == [1,2,3,4] == [r["phase"] for r in controls] and
                len({r["context"] for r in controls+after}) == 1, "Need four choices in one melee context")
        array = controls[0]["array"]
        require(array and [(r["testKey"],r["testArray"]) for r in controls] ==
                [(0,array),(0xffffffff,array),(0,0),(0xffffffff,0)] and
                [r["array"] for r in after] == [array,array,0,array], "Invalid refresh controls")
        for r in after:
            t = .9 if r["phase"] == 4 else .566667
            require(abs(r["source"]-.9) < .00001 and abs(r["time"]-t) < .00001 and
                    abs(r["reach"]-math.hypot(*interpolate(attacks["Attack2"],t,False))) < .0001 and
                    r["maximum"] == r["reach"], f"Unexpected refresh: {r}")
        print("Source vs candidate", [(r["source"],r["time"]) for r in after])
    builds = [r for r in own if r["stop"] == "build"]
    if "observed" in data:
        lines = data["observed"]
        ai = [r for r in lines if r[0]=="ai" and int(r[1])==actor]
        native = [r for r in lines if r[0]=="candidate" and int(r[1])==actor and r[3]==EVENT]
        require(lines[0][-1]=="0" and len(native)==len(ai)==len(keys) and
                sum(int(r[5]) for r in ai)==len(builds) and sum(int(r[6]) for r in ai)==len(samples),
                "Native and WineDbg sampling counts differ")
        for r,p,c in zip(keys,ai,native):
            require(int(p[2])==int(c[2]) and abs(int(p[2])-r["draw"])<=1 and int(p[3])==r["newKey"] and
                    float(p[7])==r["factor"] and int(c[8])==(int(p[6])>0), "Inspector context mismatch")
            if "phase" in r:
                w = after[r["phase"]-1]
                require(abs(float(p[8])-w["maximum"])<.0001 and abs(float(c[5])-w["time"])<.00001 and
                        abs(float(c[6])-w["reach"])<.0001 and int(p[6])==(2 if r["phase"]==4 else 0) and
                        (float(c[4])==-1 if r["phase"]==3 else abs(float(c[4])-w["source"])<.00001),
                        "Inspector refresh disagrees with WineDbg")
        print("Matched native observations:",len(ai))
    require(builds and all(r["key"] == 0xffffffff and not r["array"] for r in builds) and
            len(stores) == 2*(len(builds)+(mode == "refresh")), "Unexpected context rebuild")
    if mode == "moving":
        speed = [r for r in records if r["stop"] == "speed" and r["actor"] == actor]
        require(speed and len(speed) == sum(r["event"] == EVENT for r in checks) and
                all(r["event"] == EVENT and r["reach"] == -1 for r in speed), "Missing moving branch")
    require(checks and sent and all(r["actor"] == actor for r in checks + sent), "Missing AI choice")
    resampled = False
    for r in own:
        if r["stop"] == "key" and r.get("phase") == 4:
            resampled = True
        if r["stop"] not in ("store","check","send"):
            continue
        clip = r["event"].removeprefix("attackStart_")
        moving = mode == "moving" and clip == "Attack2"
        t = .866667 if clip == "Attack1" else .9 if mode == "cache" or resampled else .566667
        hit = interpolate(attacks[clip],t,False)
        require(r["key"] == 0 and r["array"] and r["factor"] == 1 and abs(r["time"]-t) < .00001 and
                math.dist(hit,r["hit"]) < .0001 and math.dist(attacks[clip][-1][1:],r["end"]) < .0001 and
                abs(r["reach"]-(-1 if moving else math.hypot(*hit))) < .0001, f"Bad prediction: {r}")
    hits = [e["frame"] for e in data["events"] if e["tag"] == "HitFrame" and e["frame"]]
    if mode in ("stock","cache"):
        require(hits, "No AI Attack2 receipt in this run")
    for f in hits:
        sources = [s for s in f["sources"] if s["name"] == "HitFrame"]
        require(f["clip"] == "Attack2" and f["binding"] == 1 and not f["truncated"] and
                {s["kind"] for s in sources} == {"annotation","clone"} and
                any(s["kind"] == "clone" and s["annotation"] for s in sources) and
                all(abs(s["time"]-.566667)<.00001 for s in sources) and
                .565 < f["local"] < .627 and
                next((r["event"] for r in reversed(sent) if r["seq"] <= f["seq"]),None) == EVENT,
                "Unexpected Attack2 receipt")
    print("Attack2 reach/time", [(r["reach"],r["time"]) for r in stores if r["event"] == EVENT],
          "received", [f["local"] for f in hits])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["stock", "cache", "refresh", "moving"])
    parser.add_argument("--project", default="HorseProject")
    parser.add_argument("--base", choices=["Shadowmere"])
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--inspector", action="store_true", help="compare native SetData samples with WineDbg")
    args = parser.parse_args()
    if args.project != "HorseProject" and (args.base or args.mode != "stock"):
        parser.error("The controlled edits target HorseProject only")
    if args.inspector and (args.project != "HorseProject" or args.mode == "moving"):
        parser.error("Use --inspector with HorseProject stock, cache or refresh")
    name = f"melee-{args.base or args.project}-{args.mode}" + ("-ui" if args.inspector else "")
    if not args.offline:
        capture(args.project, args.mode, name, args.base, args.inspector)
    verify(name)
