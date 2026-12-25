"""Horse Idle resource identity before/after a same-path replacement in QASmoke."""
import argparse
import json
import os
from pathlib import Path
import re
import struct
from tempfile import TemporaryDirectory

import numpy as np

from animation_write import AnimationWriter
from contact import stage_curves
from creatures import select
from event_write import archive, digest, physical
from preview import ACTOR, CONTACT, GAME, OUT, REPLAY, ROSTER, TRIAL, sandbox
from speed import test_cell
from speed_write import helper, staged
from verify import EXE, check_ledger, observe, require

IDLE = "meshes/actors/horse/animations/idle.hkx"
STOCK = "c6027e2b19625effc2efb9b22a4bf744d193b79b2e855a8ef9c17902852d3482"
FILE = [4250954249,7891816,2682081315]
ROOT = OUT/"idle-reload"


def template():
    ROOT.mkdir(exist_ok=True)
    stock = archive(IDLE)
    require(digest(stock)==STOCK,"Unexpected stock horse idle")
    with TemporaryDirectory(dir=ROOT) as folder:
        source, dest = Path(folder)/"source.hkx", Path(folder)/"reference.hkx"
        source.write_bytes(stock)
        info = json.loads(helper("--idle-template",str(source),str(dest)))
        reference = dest.read_bytes()
        require(digest(reference)==info["Hash"] and list(map(int,info["file"]))==FILE,"Wrong template")
    return stock, reference, info["offset"]


def transforms(blob, offset):
    return np.frombuffer(blob, "<f4", count=121*53*12, offset=offset).reshape(121,53,12)


def changed(reference, offset, lift):
    blob = bytearray(reference)
    transforms(blob,offset)[:,1,2] += lift  # Horse_COM local Z
    return bytes(blob)


def replace(path, blob):
    with staged(path,blob) as temp:
        os.replace(temp,path)
    require(path.read_bytes()==blob,"Loose HKX did not round-trip")


def setup(session, root, trial, editor=None):
    if editor:
        editor.stage(session,1)
    else:
        w = AnimationWriter(root/"Data",root/"history","HorseProject")
        w.stage(trial)
    actor, = [a for a in select(stage_curves()) if a["project"]==(editor.project if editor else "HorseProject")]
    local, master = actor["form"].split(":")
    struct.pack_into("<I", session, CONTACT, 7)
    struct.pack_into("<I", session, CONTACT+TRIAL.size-4, 2436)
    for i in range(2):
        ACTOR.pack_into(session, ROSTER+i*ACTOR.size, int(local,16),master.encode())
    return physical(GAME/"Data", editor.key if editor else IDLE)


def roster(session):
    return [ACTOR.unpack_from(session,ROSTER+i*ACTOR.size)[0] for i in range(2)]


def builds():
    return {f.name:digest(f.read_bytes()) for f in (EXE,OUT/"native/HavokLiveEditor.dll",REPLAY,REPLAY.with_name("HKSK.dll"))}


def trace(va,command,pointer,session,path,edit, cold):
    def reg(name):
        return int(command(f"print ${name}").strip(),16)

    def word(address):
        return pointer(address) & 0xffffffff

    def file(p):
        return [word(p+i) for i in (0,4,8)]

    probes = {}
    def watch(key, offset=0, condition=None):
        bp = re.search(r"Breakpoint (\d+) at ",command(f"break *{va[key]+offset:#x}"))
        require(bp,"Cannot watch idle")
        if condition:
            require(not command(f"condition {bp[1]} {condition}").strip(),"Failed condition")
        probes[bp[1]]=key

    watch(63981,condition="(*(int*)($r8+0x70) & 65535) == 4")
    watch(63989)
    # Cold: read the actual output just after the indirect call, before RDI is reused.
    watch(59278,0x1d8 if cold else 0x1d4,"(*(int*)($rsi+0x70) & 65535) == 4")
    watch(50790)
    clips, seen, records = {}, set(), []
    replaced = False
    for _ in range(1200):
        response = command("cont",90)
        bp = re.search(r"Stopped on breakpoint (\d+) at ",response)
        require(bp and bp[1] in probes,response[-500:])
        key = probes[bp[1]]
        draw = TRIAL.unpack_from(session,CONTACT)[3]
        if key==50790:
            if session[CONTACT+4]:
                return dict(actors=roster(session),records=records)
            continue
        row = dict(id=key,draw=draw,replaced=replaced)
        if key==63989:
            if file(reg("rdx"))!=FILE:
                continue
            row.update(caller=pointer(reg("rsp"))-va[63981])
        elif key==63981:
            graph = pointer(pointer(pointer(reg("rdx"))+0x58)+0x30)
            if command(f"x/s {pointer(graph+0x1f0):#x}").strip()!="HorseProject":
                continue
            table = pointer(graph+0x200)
            entry = pointer(table+0x40)+32*4
            require(word(table+0x50)>4 and file(entry)==FILE,"Wrong Idle ID")
            clip = reg("r8")
            actor = word(pointer(graph+0x210)+0x14)
            clips[clip]=actor
            row.update(actor=actor,clip=clip,entry=entry,graph=graph,file=FILE)
        else:
            clip = reg("rsi")
            if clip not in clips:
                continue
            control = pointer(clip+0x88)
            binding = pointer(control+0x38)
            anim = pointer(binding+0x18)
            require(pointer(control)==va[232980] and pointer(binding)==va[232725] and anim==reg("r15" if cold else "rcx"),
                    "Unexpected animation control")
            row.update(actor=clips[clip],clip=clip,control=control,binding=binding,anim=anim,
                       spline=pointer(anim)==va[233278],tracks=reg("rbx" if cold else "r8")&0xffffffff)
            if cold:
                require(2<=row["tracks"]<=53,"Missing Horse_COM track")
                row.update(interleaved=pointer(anim)==va[233268],
                           generated=struct.unpack("<f",struct.pack("<I",word(reg("rdi")+48+8)))[0])
            elif not replaced and draw>=18:
                replace(path,edit)
                replaced = True
                records.append(dict(id="replace",draw=draw))
        if key not in seen:
            command("bt")
            seen.add(key)
        if key!=59278 or not any(r.get("actor")==row["actor"] and r["id"]==key and
                r["draw"]//50==draw//50 and r.get("anim")==row["anim"] for r in records):
            print(row,flush=True)
        records.append(row)
        if cold and key==59278 and all(sum(r["id"]==59278 and r["actor"]==a for r in records)>=6
                                        for a in roster(session)):
            return dict(actors=roster(session), records=records)
    raise RuntimeError("Too many Idle stops")


def probe(offline, cold):
    report = OUT/("idle-cold.json" if cold else "idle-cache.json")
    if not offline:
        stock, ref, offset = template()
        edit = changed(ref,offset,12)
        d = dict(builds=builds(),stock=digest(stock),edited=digest(edit))
        with sandbox() as session, test_cell(loose=True,cell="QASmoke",gait=True), TemporaryDirectory(dir=OUT) as tmp:
            path = setup(session,Path(tmp),2)
            path.parent.mkdir(parents=True,exist_ok=True)
            replace(path,edit if cold else stock)
            try:
                observe(check_ledger(), lambda *args:d.update(trace(*args,session,path,edit,cold)),
                        log_name=report.with_suffix(".log").name)
            finally:
                path.unlink()
                require(not path.exists() and archive(IDLE)==stock,"Archive-only rollback failed")
                d["rolledBack"]=True
            report.write_text(json.dumps(d,indent=2))
    d=json.loads(report.read_bytes())
    require(len(set(d["actors"]))==2 and all(d["actors"]),"Missing two horses")
    if cold:
        require(d["rolledBack"] and d["stock"]==STOCK and d["edited"]==json.loads(
            (OUT/"idle-cache.json").read_bytes())["edited"],"Different cold fixture")
    for actor in d["actors"]:
        samples=[r for r in d["records"] if r["id"]==59278 and r["actor"]==actor]
        requests=[r for r in d["records"] if r["id"]==63981 and r["actor"]==actor]
        print(hex(actor),"samples",len(samples),"activations",[r["draw"] for r in requests])
        if cold:
            require(len(samples)>=6 and all(r["interleaved"] and abs(r["generated"]-124.7)<1 for r in samples),
                    f"Unexpected cold pose: {samples[:2]}")
            print("Cold interleaved Horse_COM Z:",[round(r["generated"],3) for r in samples[:6]])
            continue
        require(any(not r["replaced"] for r in samples) and any(r["replaced"] for r in requests) and
                any(r["draw"]>=requests[-1]["draw"] for r in samples),"Missing reactivation")
        # R8 is the partial request, not the number of tracks in the HKX.
        require(all(r["spline"] and 1<=r["tracks"]<=53 for r in samples),"Unexpected resource")
        print("Partial track counts:",sorted({r["tracks"] for r in samples}))
    for key in ("entry","binding","anim"):
        require(len({r[key] for r in d["records"] if key in r})==1,f"Different {key} objects")
    demands = [r for r in d["records"] if r["id"]==63989]
    require(not any(r["replaced"] for r in demands),"Unexpected new Idle demand")
    print("Idle demands:",demands)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--cold", action="store_true",help="load the edit at startup with the preview off")
    args = parser.parse_args()
    probe(args.offline,args.cold)
