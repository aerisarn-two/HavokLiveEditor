"""Watch a HorseProject idle HKX and preview its pose on the first of two horses."""
import argparse
import json
import os
import re
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import threading
from time import perf_counter as clock

import numpy as np

from contact import run
from idle_probe import STOCK, builds, replace, roster, setup, template, transforms
from hkx_reload import Reload, poses, quiet_pair
from preview import (CAPACITY, CONTACT, GAME, OUT, RELOAD, RELOAD_ROWS, RELOAD_SAMPLE,
                     samples, sandbox)
from speed import test_cell
from speed_write import digest, staged
from verify import check_ledger, observe, require


def validate(blob, reference, offset):
    end = offset+transforms(reference,offset).nbytes
    require(len(blob)==len(reference) and blob[:offset]==reference[:offset] and blob[end:]==reference[end:],
            "Expected the same SE Idle template, skeleton, mapping, annotations and timing")
    pose = transforms(blob,offset)
    require(np.isfinite(pose).all() and np.abs(pose).max()<=1024, "Nonfinite or excessive transform")
    require(not pose[:,:,[3,11]].any() and (pose[:,:,8:11]==1).all(), "Changed scale or padding")
    require(np.abs((pose[:,:,4:8]**2).sum(axis=2)-1).max()<=.001, "Non-unit quaternion")
    require(np.array_equal(pose[:,0],transforms(reference,offset)[:,0]), "Changed root track")
    return blob[offset:end]


def rows(session, start=0):
    n, = struct.unpack_from("<I",session,RELOAD+16)
    require(n<=CAPACITY,"Idle sample overflow")
    for i in range(start,n):
        ready,actor,draw,rev,applied,local,generated,scene,partial,flags,binding,sampled,root,*motion = RELOAD_SAMPLE.unpack_from(
            session,RELOAD_ROWS+i*RELOAD_SAMPLE.size)
        if not ready:
            break
        yield dict(actor=actor,draw=draw,revision=rev,applied=bool(applied),
                   local=local,generated=generated,scene=scene,partial=partial,flags=flags,binding=binding,
                   sampled=sampled,rootZ=root,motion=motion)


def snapshot(path,limit):
    if not path.exists():
        return None
    require(path.is_file() and not path.is_symlink(),"Expected a regular HKX")
    with path.open("rb") as f:
        return f.read(limit+1)


def watch(session, path, editor, smoke, report, stop):
    # Stable snapshots and one outstanding publication. A rejected file never
    # replaces the active generation; exact stock bytes remove the overlay.
    history, changes = report["samples"], report["changes"]
    stock, reference = editor.stock, editor.raw
    base = report["base"]
    previous = stock
    candidate, since = None, 0
    levels = (12,None,-8,0,12,0)
    due = 32
    written = pending = None
    presented = 0
    latest = {}
    signature = None
    while not stop.wait(.002) and not session[CONTACT+4]:
        fresh = list(rows(session,len(history)))
        history.extend(fresh)
        end = min(len(history),struct.unpack_from("<I",session,RELOAD+28)[0])
        visible = history[presented:end]
        presented = end
        for r in fresh:
            latest[r["actor"]] = r["draw"]
        now = clock()
        if not history:
            continue
        actor, peer = roster(session)
        draw, = struct.unpack_from("<I",session,CONTACT+12)
        if smoke and draw>=due and pending is None and all(draw-latest.get(a,-10)<=1 for a in (actor,peer)):
            # Wait out transitions, not just a fixed timer. Require both actors
            # on Idle before testing the next same-path replacement.
            z = base+next((c["lift"] for c in reversed(changes) if c["kind"]!=2),0)
            if not all(len({r["draw"] for r in history[-100:] if r["actor"]==a and
                       draw-12<=r["draw"] and abs(r["scene"]-expected)<1})>=9
                       for a,expected in ((actor,z),(peer,base))):
                continue
            if len(changes)==len(levels):
                struct.pack_into("<I",session,RELOAD+24,1)
                return
            lift = levels[len(changes)]
            blob = stock if lift==0 else reference[:1024] if lift is None else bytearray(reference)
            if lift:
                poses(editor.info,blob)[:,editor.marker,2] += lift
            with staged(path,blob) as temp:
                pending = len(changes)+1
                os.replace(temp,path)
                written = clock()
            due = draw+18
            continue
        serial, consumed = struct.unpack_from("<II",session,RELOAD)
        if pending is not None and consumed==serial==pending:
            last = changes[-1]
            if last["kind"]==2:
                if struct.unpack_from("<I",session,RELOAD+12)[0]==serial:
                    due = draw+18
                    pending = None
            else:
                expected = base+last["lift"]
                for row in fresh:
                    if row["actor"]!=actor or row["revision"]!=serial:
                        continue
                    for field in ("generated","scene"):
                        if abs(row[field]-expected)<1:
                            last.setdefault(field+"Ms",round(1000*(now-written),3))
                if any(r["actor"]==actor and r["revision"]==serial and abs(r["scene"]-expected)<1
                       for r in visible):
                    last.setdefault("presentMs",round(1000*(now-written),3))
                if "presentMs" in last and "sceneMs" in last and "generatedMs" in last:
                    print("Observed",last,flush=True)
                    pending = None
        if serial!=consumed:
            continue
        try:
            stat = path.stat() if path.exists() else None
            identity = (stat.st_ino,stat.st_size,stat.st_mtime_ns,stat.st_ctime_ns) if stat else ()
            if not since and signature==identity:
                continue
            data = snapshot(path,len(reference))
            signature = identity
        except OSError:
            continue
        if data==previous:
            candidate, since = None, 0
            continue
        if not since or data!=candidate:
            candidate, since = data,now
            continue
        if now-since<.012:
            continue
        candidate = data
        if not smoke and data!=stock:
            try:
                require(data is not None,"Missing Idle file")
                validate(data,reference,editor.info["offset"])
            except RuntimeError:
                data = None
        record = editor.publish(session,data)
        if smoke:
            record["lift"] = levels[len(changes)]
        changes.append(record)
        previous, candidate, since = candidate,None,0


def verify(d):
    actor,peer = d["actors"]
    changes = d["changes"]
    require(actor and peer and actor!=peer and d["status"]==1,"Missing two actors")
    require([c["kind"] for c in changes]==[1,2,1,0,1,0] and d["mailbox"]==[6,6,0,2],
            f"Incomplete reload sequence: {d['mailbox']}")
    require([c["lift"] for c in changes]==[12,None,-8,0,12,0] and
            [c["revision"] for c in changes]==list(range(1,7)),"Unexpected edit sequence")
    base = d.get("base",112.7)
    deer = d.get("project")=="DeerProject"
    expected = "3d2ed55745ca1779e939678fd1d7906a6c0eabd72c7095ffb842e80ba4b385f6" if deer else STOCK
    require(changes[0]["sha256"]==changes[4]["sha256"] and
            changes[3]["sha256"]==changes[5]["sha256"]==d["stock"]==expected,"Rollback changed bytes")
    curve = d["comZ"]
    require(len(curve)==(101 if deer else 121) and set(r["actor"] for r in d["samples"])=={actor,peer},"Wrong idle capture")
    for form in (actor,peer):
        samples = [r for r in d["samples"] if r["actor"]==form and r["draw"]>=5]
        require(samples and all(0<=r["local"]<=4.001 for r in samples),"Invalid idle clock")
        for i in range(7):
            low = 5 if not i else changes[i-1]["draw"]+3
            high = changes[i]["draw"] if i<6 else 10000
            window = [r for r in samples if low<=r["draw"]<high]
            rev = 0 if form==peer else (1 if i==2 else i)
            z = base + (changes[rev-1]["lift"] if rev else 0)
            require(len({r["draw"] for r in window if abs(r["scene"]-z)<1})>=6 and
                    all(r["revision"]==rev and r["applied"]==bool(rev and changes[rev-1]["kind"])
                    and abs(r["generated"]-z)<1 for r in window),
                    f"Unexpected {form:08X} phase {i}: {window[:2]}")
        if form==peer:
            require(all(not r["applied"] and not r["revision"] and abs(r["generated"]-base)<1 and
                        abs(r["scene"]-base)<1 for r in samples),"Bystander changed")
        else:
            errors = []
            for r in samples:
                if r["applied"]:
                    require(r["revision"] in (1,3,5),"Invalid pose revision")
                    expected = np.interp(r["local"]*30,np.arange(len(curve)),curve) + changes[r["revision"]-1]["lift"]
                    errors.append(abs(r["generated"]-expected))
            require(errors and max(errors)<.0001,"Edited pose disagrees with clip time")
            print(f"{len(errors)} poses replayed at live clip times, max Z error {max(errors):.8f}")
        print(f"{form:08X}: {len(samples)} Idle samples, 7 phases verified")
    timings = [r for r in changes if r["kind"]!=2]
    print("Scene + completed Present ms:",[r["presentMs"] for r in timings])
    require(all(0<=r["generatedMs"]<=r["sceneMs"]<=r["presentMs"]<250 for r in timings),
            "Missed the 250 ms scene + Present target; inspect Idle gaps and transitions")


def capture(source, screenshot, deer=False):
    from animation_write import AnimationWriter
    project, clip = ("DeerProject","CLIP_Idle_Default") if deer else ("HorseProject","Idle")
    smoke = source is None
    with sandbox() as session, test_cell(loose=True,cell="QASmoke",gait=True), TemporaryDirectory(dir=OUT) as tmp:
        root = Path(tmp)
        w = AnimationWriter(root/"Data",root/"history",project)
        editor = Reload(w,clip,source or root/"idle.hkx")
        stock, ref = editor.stock, editor.raw
        curve = poses(editor.info,ref)[:,editor.marker,2]
        report = dict(builds=builds(),project=project,entry=editor.entry,bone=editor.bone,
                      stock=digest(stock),reference=digest(ref),samples=[],changes=[],
                      base=float(np.mean(curve)),comZ=curve.tolist())
        path = setup(session,root,8,editor)
        path.parent.mkdir(parents=True,exist_ok=True)
        replace(path,stock)
        if screenshot:
            (GAME/"hle-shot.request").touch()
        struct.pack_into("<I",session,RELOAD+20,int(smoke))
        stop, errors = threading.Event(), []
        def worker():
            try:
                watch(session,path if smoke else source,editor,smoke,report,stop)
            except Exception as exc:
                errors.append(exc)
                struct.pack_into("<I",session,RELOAD+24,1)
        name = "deer-reload-smoke" if deer else "idle-reload-smoke" if smoke else "idle-watch"
        listener = threading.Thread(target=worker)
        listener.start()
        def start(va,command,pointer):
            if deer:
                bp = re.search(r"Breakpoint (\d+) at ",command(f"break *{va[63823]:#x}"))
                require(bp and f"Stopped on breakpoint {bp[1]} at " in command("cont",80),"No first query")
                command(f"delete break {bp[1]}")
                quiet_pair(va,command,pointer)
            run(va,command,pointer,session,False)
        try:
            observe(check_ledger(), start, log_name=name+".log")
        finally:
            stop.set()
            listener.join()
            replace(path,stock)
        if errors:
            raise errors[0]
        report["samples"].extend(rows(session,len(report["samples"])))
        report.update(status=session[16],actors=roster(session),mailbox=list(struct.unpack_from("<4I",session,RELOAD)))
        report["positions"] = {r["form"]:r["frame"]["position"] for r in samples(session) if r["frame"]}
        (OUT/(name+".json")).write_text(json.dumps(report,allow_nan=False))
        if screenshot:
            from PIL import Image
            for frame,suffix in ([("baseline","-baseline")] if smoke else [])+[("frame","")]:
                shot = GAME/f"hle-{frame}.dds"
                require(shot.exists(),f"No confirmed {frame} captured")
                with Image.open(shot) as im:
                    im.save(OUT/(name+suffix+".png"))
    if smoke:
        verify(report)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--smoke",action="store_true",help="replace idle.hkx repeatedly inside temporary Data")
    mode.add_argument("--offline",action="store_true",help="verify the last smoke capture")
    mode.add_argument("--watch",type=Path,help="preview pose edits in this existing interleaved HKX")
    mode.add_argument("--export",type=Path,help="create a new editable HKX from the stock idle")
    parser.add_argument("--screenshot",action="store_true")
    parser.add_argument("--deer",action="store_true")
    args = parser.parse_args()
    if args.deer and not (args.smoke or args.offline):
        parser.error("--deer requires --smoke or --offline")
    if args.export:
        _,ref,offset = template()
        validate(ref,ref,offset)
        with args.export.open("xb") as f:
            f.write(ref)
    elif args.offline:
        verify(json.loads((OUT/("deer-reload-smoke.json" if args.deer else "idle-reload-smoke.json")).read_bytes()))
    else:
        if args.watch and not args.watch.is_file():
            parser.error("--watch requires an existing file")
        capture(args.watch,args.screenshot,args.deer)
