"""Resolve one creature binding, validate immutable revisions and serve the Actors HKX panel."""
from contextlib import contextmanager
import json
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory
import threading
from time import perf_counter

import numpy as np

from animation_write import text
from event_write import archive, commit, overrides, physical, restore
from preview import (CONTACT, GAME, RELOAD, RELOAD_CHANGE, RELOAD_COMMAND, RELOAD_META,
                     RELOAD_POSE, RELOAD_ROWS)
from speed_write import digest, helper
from verify import require

SPEC = struct.Struct("<12If128s128s256s256s")
LIMIT = 64*1024*1024


def quiet_pair(va,command,pointer):
    # Disposable QASmoke only. 22854 toggles ProcessLists::runDetection at +1.
    lists = pointer(va[400315])
    require(lists and lists+0x30 in [pointer(lists+0x90+i*8) for i in range(4)],
            "Unknown process lists")
    before = pointer(lists)
    require((before>>8)&255 in (0,1), "Unexpected detection state")
    if before&256:
        require(not command(f"set *(char*){lists+1:#x} = 0").strip() and pointer(lists)==before-256,
                "Could not disable detection")


def value(raw, at):
    return struct.unpack_from("<f", raw, at)[0]


def decode(blob):
    require(blob and 256 <= len(blob) <= LIMIT, "Missing, partial or oversized HKX")
    start, size = struct.unpack_from("<I12xI",blob,180)
    require(blob[160:168]==b"__data__" and start>=208 and start+size==len(blob), "Incomplete SE packfile")
    with TemporaryDirectory() as t:
        src, dest = Path(t)/"source.hkx", Path(t)/"raw.hkx"
        src.write_bytes(blob)
        info = json.loads(helper("--hkx-pose", str(src), str(dest)))
        raw = dest.read_bytes()
        require(digest(blob)==info["hash"] and digest(raw)==info["rawHash"], "HKX decoder mismatch")
        return info, raw


def poses(info, raw):
    n, k = info["frames"], info["tracks"]
    return np.frombuffer(raw, "<f4", n*k*12, info["offset"]).reshape(n,k,12)


def snapshot(path):
    if not path.exists():
        return None
    require(path.is_file() and not path.is_symlink(), "Expected a regular HKX")
    with path.open("rb") as f:
        return f.read(LIMIT+1)


class Reload:
    def __init__(self, writer, clip, watch):
        self.writer = writer
        self.watch = watch.absolute()
        self.project = writer.project["Stem"]
        records = writer.events.records[clip]
        require(len(records)==1 and clip in writer.events.clips, "Missing or ambiguous creature clip")
        self.clip = writer.events.clips[clip]
        self.record, = records
        self.key = self.record["animation"]
        self.users = sorted(writer.events.users[self.key])
        self.shared = any(p!=self.project for p,_ in self.users)
        self.path = physical(writer.data,self.key)
        require(self.key.startswith(writer.events.index["root"]+"/") and
                not self.watch.resolve().is_relative_to(writer.data.resolve()), "Watch a separate working file outside Data")
        loose = writer.events.loose
        self.inputs = {k:digest(Path(v).read_bytes()) for k,v in loose.items()}
        index = json.loads(helper("--reload-index", self.project, request=json.dumps(loose).encode()))
        entries = [e for e in index["entries"] if e["path"]==self.key]
        require(len(entries)==1, "Missing or ambiguous character binding")
        self.entry, = entries
        self.stock = self.path.read_bytes() if self.key in loose else archive(self.key)
        require(digest(self.stock)==writer.events.index["hashes"][self.key],
                "Animation changed during binding resolution")
        self.info, self.raw = decode(self.stock)
        i = self.info
        self.duration = value(self.raw,i["duration"])
        bones = index["bones"]
        mapping = i["map"] or list(range(i["tracks"]))
        require(i["skeleton"]==bones[0] and len(mapping)==len(set(mapping))==i["tracks"] and
                min(mapping)>=0 and max(mapping)<len(bones) and
                (not i["floatMap"] or (len(set(i["floatMap"]))==len(i["floatMap"])==i["floats"]
                                       and min(i["floatMap"])>=0)), "Incompatible rig or track map")
        self.marker = mapping.index(1) if 1 in mapping else 0
        self.bone = bones[mapping[self.marker]]
        self.changes = []
        self.saved = None
        self.validate(self.raw)

    def stage(self, session, smoke=0):
        self.writer.stage(8)
        i = self.info
        with (GAME/"hle-reload.bin").open("xb") as f:
            f.write(SPEC.pack(self.writer.clips.index(self.clip), self.entry["index"], *map(int,self.entry["file"]),
                              i["tracks"], i["floats"], len(i["map"]), len(i["floatMap"]), i["blend"],
                              self.marker, len(self.users), self.duration, text(i["skeleton"],128),
                              text(self.bone,128), text(self.key,256), text(str(self.watch),256)))
            for key in ("map","floatMap"):
                f.write(struct.pack(f'<{len(i[key])}h', *i[key]))
        struct.pack_into("<I",session,RELOAD+20,smoke)
        struct.pack_into("<I",session,RELOAD_COMMAND,int(not self.shared and smoke not in (1,5)))

    def validate(self, blob):
        # Fast path: only transform bytes may differ from the decoded reference.
        start = self.info["offset"]
        end = start+poses(self.info,self.raw).nbytes
        if blob and len(blob)==len(self.raw) and blob[:start]==self.raw[:start] and blob[end:]==self.raw[end:]:
            i, raw = self.info | {"codec":1}, blob
        else:
            i, raw = decode(blob)
        require(all(i[k]==self.info[k] for k in ("skeleton","map","tracks","floats","floatMap","blend")),
                "Changed skeleton, binding, blend or track map")
        duration = value(raw,i["duration"])
        require(.25*self.duration<=duration<=4*self.duration, "Duration outside 0.25–4x range")
        if duration!=self.duration:
            require(not self.record["enforced"] and not self.clip["CropStartTime"] and
                    not self.clip["CropEndTime"] and self.record["mode"] in (0,1), "Unsupported clip clock")
        old = self.info["events"]
        require(len(old)==len(i["events"]), "Changed annotation count")
        changes, last = [], {}
        ordered = True
        for a,b in zip(old,i["events"]):
            track, name = b["track"], b["text"]
            require(track==a["track"] and name==a["text"] and name, "Changed annotation identity")
            before, after = value(self.raw,a["offset"]), value(raw,b["offset"])
            require(0<=after<=duration, "Out-of-range annotation")
            ordered &= last.get(track,0)<=after
            last[track] = after
            if before!=after:
                require(track==0 and len(self.users)==1 and not self.record["flags"]&16,
                        "Retiming requires one annotation owner")
                names = [e["name"] for e in self.record["occurrences"] if e["source"]["Kind"]=="annotation"
                         and e["source"]["Text"]==name and abs(e["source"]["Raw"]-before)<.00001]
                require(len(names)==1, "Missing or ambiguous annotation event")
                changes.append((before,after,text(names[0],96)))
        # Stock wolf/fox breathing annotations are grouped by name on one track.
        # Preserve their exact order for pose edits; never silently sort them.
        require(not changes or ordered, "Unordered annotation edit")
        require(len(changes)<=128, "Too many retimed annotations")
        p = poses(i,raw)
        require(np.isfinite(p).all() and np.abs(p).max()<=100000 and not p[:,:,[3,11]].any() and
                np.abs(p[:,:,8:11]).max()<=100 and np.abs((p[:,:,4:8]**2).sum(axis=2)-1).max()<=.002,
                "Invalid transform, scale or quaternion")
        floats = np.frombuffer(raw,"<f4",i["frames"]*i["floats"],i["floatOffset"])
        require(np.isfinite(floats).all() and (not floats.size or np.abs(floats).max()<=100000),
                "Invalid float track")
        data = p.tobytes()+floats.tobytes()+bytes(-floats.nbytes%16)
        motion = i["motion"]
        require(motion or not self.info["motion"], "Removed extracted motion")
        if motion:
            axes = np.frombuffer(raw,"<f4",8,motion["axes"])
            curve = np.frombuffer(raw,"<f4",motion["count"]*4,motion["offset"])
            require(value(raw,motion["duration"])==duration and list(axes)==[0,0,1,0,0,1,0,0] and
                    np.isfinite(curve).all() and np.abs(curve).max()<=100000 and not self.record["flags"]&32,
                    "Invalid or disabled extracted motion")
            data += axes.tobytes()+curve.tobytes()
        require(len(data)<=RELOAD_ROWS-RELOAD_POSE, "Revision exceeds 32 MiB")
        meta = struct.pack("<4If",i["frames"],motion["count"] if motion else 0,len(changes),i["codec"],duration)
        return data, meta+b"".join(RELOAD_CHANGE.pack(*e) for e in changes)

    def publish(self, session, blob):
        serial, consumed = struct.unpack_from("<II",session,RELOAD)
        require(serial==consumed, "Unconsumed reload")
        kind, reason = 0, ""
        if blob!=self.stock:
            try:
                data, meta = self.validate(blob)
                session[RELOAD_POSE:RELOAD_POSE+len(data)] = data
                session[RELOAD_META:RELOAD_META+len(meta)] = meta
                kind = 1
            except (RuntimeError, ValueError, OSError, subprocess.SubprocessError, struct.error) as error:
                kind, reason = 2, str(error)
        struct.pack_into("<160s",session,RELOAD_COMMAND-160,reason.encode("ascii","replace")[:159])
        record = dict(revision=serial+1,kind=kind,reason=reason,sha256=digest(blob) if blob else None,
                      draw=struct.unpack_from("<I",session,CONTACT+12)[0])
        self.changes.append(record)
        struct.pack_into("<I",session,RELOAD+8,kind)
        struct.pack_into("<I",session,RELOAD,serial+1)
        print("HKX",record,flush=True)
        return record

    def check_inputs(self):
        self.writer.check_source()
        current = overrides(self.writer.data)
        require(self.inputs=={k:digest(Path(v).read_bytes()) for k,v in current.items()},
                "Loose project assets changed; reopen session")
        if self.key not in current:
            require(archive(self.key)==self.stock,"Archive changed")

    def save(self, serial):
        require(not self.shared, "Cross-project animation: preview only")
        require(self.changes and not self.saved and serial==self.changes[-1]["revision"] and
                self.changes[-1]["kind"]==1, "Stale HKX request")
        blob = snapshot(self.watch)
        require(blob and digest(blob)==self.changes[-1]["sha256"], "Working HKX changed")
        def verify(files):
            self.check_inputs()
            require(files[self.key].read_bytes()==blob and snapshot(self.watch)==blob, "HKX changed during save")
            self.validate(blob)
        commit(self.writer,dict(Clip=self.clip["Name"],revision=serial),{self.key:(self.stock,blob)},verify)
        self.saved = digest(blob)

    def rollback(self):
        restore(self.writer.data,self.writer.history/"event.json")
        self.check_inputs()

    def work(self, session, stop):
        previous, candidate, since = self.stock, None, 0
        signature = None
        while True:
            state, request = struct.unpack_from("<II",session,RELOAD_COMMAND)
            if state in (2,5):
                try:
                    if state==2:
                        self.save(request)
                        status, result = 3, f"Saved HKX #{request} ({self.saved[:12]})"
                    else:
                        self.rollback()
                        status, result = 6, "Disk restored. Preview remains local."
                except Exception as error:
                    status, result = (4 if state==2 else 3), str(error)
                struct.pack_into("<160s",session,RELOAD_COMMAND+16,result.encode("ascii","replace")[:159])
                struct.pack_into("<I",session,RELOAD_COMMAND,status)
            if stop.wait(.003):
                return
            if session[16]!=1:
                continue
            serial, consumed = struct.unpack_from("<II",session,RELOAD)
            if serial!=consumed:
                continue
            try:
                stat = self.watch.stat() if self.watch.exists() else None
                identity = (stat.st_ino,stat.st_size,stat.st_mtime_ns,stat.st_ctime_ns) if stat else ()
                if signature==identity and not since:
                    continue
                blob = snapshot(self.watch)
                signature = identity
            except OSError:
                continue
            if blob==previous:
                candidate, since = None, 0
            elif not since or blob!=candidate:
                candidate, since = blob, perf_counter()
            elif perf_counter()-since>=.012:
                self.publish(session,blob)
                previous, candidate, since = blob, None, 0

    @contextmanager
    def serve(self, session):
        stop, errors = threading.Event(), []
        def run():
            try:
                self.work(session,stop)
            except Exception as error:
                errors.append(error)
                struct.pack_into("<I",session,RELOAD+24,1)
        worker = threading.Thread(target=run)
        worker.start()
        try:
            yield
        finally:
            stop.set()
            worker.join()
        if errors:
            raise errors[0]
