"""Resolve the owning HKX and journal a single event edit across cache and source files."""
from collections import defaultdict
from contextlib import ExitStack
import json
import math
import os
from pathlib import Path
import struct

from speed_write import digest, existing, helper, staged
from verify import require

CACHE = "meshes/animationdatasinglefile.txt"


def physical(data, relative):
    parts = relative.split("/")
    require(relative == CACHE or (relative.startswith("meshes/actors/") and relative.endswith(".hkx")),
            "Invalid event destination")
    for part in parts:
        require(part not in ("", ".", "..") and "\\" not in part and ":" not in part and part.lower() == part,
                "Invalid asset path")
        data = existing(data, part)
    return data


def overrides(data):
    root = existing(existing(data, "meshes"), "actors")
    paths = {}
    if root.exists():
        for folder, dirs, files in os.walk(root):
            for name in dirs + files:
                path = Path(folder) / name
                require(not path.is_symlink(), f"Resolve linked asset: {path}")
                if path.suffix.lower() == ".hkx" and path.is_file():
                    key = path.relative_to(data).as_posix().lower()
                    require(key not in paths, f"Ambiguous asset: {key}")
                    paths[key] = str(path)
    return paths


def archive(key):
    return helper("--animation-bytes") if key == CACHE else helper("--actor-hkx", key)


def restore(data, journal):
    """Also recover a partially published bundle. Validate every member before undo."""
    record = json.loads(journal.read_bytes())
    pending = []
    for i, item in enumerate(record["files"]):
        key = item["key"]
        path = physical(data, key)
        require(str(path) == item["path"], "Different event destination")
        prior = journal.with_name(f"event-{i}.before").read_bytes()
        require(digest(prior) == item["before"], "Invalid event backup")
        if not item["loose"]:
            require(archive(key) == prior, "Event archive changed")
            if not path.exists():
                continue
        current = digest(path.read_bytes())
        if item["loose"] and current == item["before"]:
            continue
        require(current == item["after"], "Event asset changed after save")
        pending.append((path, item, prior))
    for path, item, prior in reversed(pending):
        require(physical(data, item["key"]) == path and digest(path.read_bytes()) == item["after"],
                "Event asset changed during rollback")
        if item["loose"]:
            with staged(path, prior) as temp:
                os.replace(temp, path)
        else:
            path.unlink()


def commit(writer, patch, changes, validate):
    journal = writer.history / "event.json"
    require(not journal.exists(), f"Recovery required: {journal}")
    files = []
    with ExitStack() as stack:
        staged_files = {}
        for i, (key, (before, after)) in enumerate(changes.items()):
            path = physical(writer.data, key)
            path.parent.mkdir(parents=True, exist_ok=True)
            loose = writer.loose if key == CACHE else key in writer.events.loose
            require(path.exists() == loose, "Event source changed")
            files.append(dict(key=key, path=str(path), loose=loose, before=digest(before), after=digest(after)))
            with (writer.history / f"event-{i}.before").open("wb") as backup:
                backup.write(before)
                backup.flush()
                os.fsync(backup.fileno())
            staged_files[key] = stack.enter_context(staged(path, after))
        validate(staged_files)
        writer.check_source()
        with journal.open("x") as f:
            json.dump(dict(patch=patch, files=files), f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        written = []
        try:
            for item in files:
                key = item["key"]
                path = physical(writer.data, key)
                require(str(path) == item["path"] and path.exists() == item["loose"], "Destination changed")
                if item["loose"]:
                    require(digest(path.read_bytes()) == item["before"], "Asset changed during save")
                    os.replace(staged_files[key], path)
                else:
                    os.link(staged_files[key], path)
                written.append(item)
                require(digest(path.read_bytes()) == item["after"], "Event write verification failed")
        except Exception:
            # Never remove a file that another writer just created.
            for item in reversed(written):
                path = physical(writer.data, item["key"])
                require(digest(path.read_bytes()) == item["after"], f"Recovery required: {journal}")
                if item["loose"]:
                    with staged(path, changes[item["key"]][0]) as backup:
                        os.replace(backup, path)
                else:
                    path.unlink()
            journal.unlink()
            raise
    writer.revision = 1
    print(f"Saved {list(changes)}: {patch}  Rollback journal: {journal}", flush=True)


def identity(source):
    return source["Path"], source["Offset"]


def near(a, b):
    return math.isclose(a, b, rel_tol=6e-6, abs_tol=.00001)


class EventIndex:
    def __init__(self, writer):
        self.writer = writer
        self.loose = overrides(writer.data)
        self.index = self.read(self.loose)
        self.clips = {c["Name"]: c for c in writer.clips}
        self.records = defaultdict(list)
        self.owners = defaultdict(set)
        self.users = defaultdict(set)
        for r in self.index["records"]:
            self.users[r["animation"]].add((r["project"], r["clip"]))
            if r["project"] == writer.project["Stem"]:
                self.records[r["clip"]].append(r)
            for event in r["occurrences"]:
                self.owners[identity(event["source"])].add((r["project"], r["clip"]))

    def read(self, mapping):
        return json.loads(helper("--event-index", str(self.writer.source), self.writer.project["Stem"],
                                 request=json.dumps(mapping).encode()))

    def stage(self, data):
        for key, path in self.loose.items():
            if key.startswith(self.index["root"]+"/"):
                dest = physical(data, key)
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(Path(path).read_bytes())

    def match(self, clip, index):
        event = clip["Events"][index]
        records = self.records[clip["Name"]]
        require(len(records) == 1, "Missing or ambiguous clip generator")
        record, = records
        hits = [e for e in record["occurrences"] if e["name"] == event["Name"]]
        cached = [e for e in clip["Events"] if e["Name"] == event["Name"]]
        if len(cached) > 1:
            require(sum(near(e["Time"], event["Time"]) for e in cached) == 1, "Ambiguous cache occurrence")
            hits = [e for e in hits if near(e["time"], event["Time"])]
        require(hits and len({e["source"]["Kind"] for e in hits}) == len(hits) and
                all(near(e["time"],hits[0]["time"]) for e in hits), "Missing or ambiguous HKX occurrence")
        return record, hits

    def resolve(self, clip, index):
        record, hits = self.match(clip, index)
        targets = {identity(e["source"]) for e in hits}
        owners = set()
        for hit in hits:
            src = hit["source"]
            owners.update(self.users[src["Path"]] if src["Kind"] == "annotation" else self.owners[identity(src)])
        # A shared annotation is one time word. Only synchronize peers that
        # unambiguously restate exactly that occurrence on the same time base.
        peers = [(clip, index, record)]
        for project, name in sorted(owners - {(record["project"], clip["Name"])}):
            require(project == record["project"], "HKX shared across projects")
            other = self.clips.get(name)
            require(other is not None, "Shared HKX has an uncached owner")
            candidates = [i for i,e in enumerate(other["Events"]) if e["Name"] == hits[0]["name"]
                          and near(e["Time"], hits[0]["time"])]
            require(len(candidates) == 1, "Shared HKX has a missing or ambiguous cache occurrence")
            i, = candidates
            peer, matches = self.match(other, i)
            require({identity(e["source"]) for e in matches} == targets and
                    all(near(e["time"], hits[0]["time"]) for e in matches) and
                    (not any(e["source"]["Relative"] for e in hits) or peer["span"] == record["span"]),
                    "Shared HKX has incompatible timings or additional sources")
            peers.append((other, i, peer))
        return peers, hits

    def label(self, clip, index):
        try:
            peers, hits = self.resolve(clip, index)
        except RuntimeError as error:
            return 0, str(error)
        mismatch = not near(hits[0]["time"], clip["Events"][index]["Time"])
        paths = " + ".join(e["source"]["Path"] for e in hits)
        label = f'{hits[0]["time"]:.5f}s  {paths}'
        if len(peers) > 1:
            label = f'Shared by {len(peers)} clips: {label}\n' + ", ".join(c["Name"] for c,_,_ in peers)
        if len(label) >= 384:
            return 0, "Too many HKX owners to display"
        return 2 if mismatch else 1, label

    def save(self, patch, clip, mode):
        w = self.writer
        index, value = patch["Index"], patch["Value"]
        require(index < len(clip["Events"]) and digest(w.source.read_bytes()) == w.hash, "Stale cache")
        peers, hits = self.resolve(clip, index)
        require(self.label(clip,index)[0], "Cannot display HKX owners")
        require(struct.pack("<f",clip["Events"][index]["Time"]) == struct.pack("<f",patch["Old"]),
                "Stale cache time")
        require(math.isfinite(value) and all(0 <= value <= r["span"] for _,_,r in peers),
                "Outside a playing clip")
        record = peers[0][2]
        require(value != patch["Old"] or not near(hits[0]["time"], value), "Unchanged event time")
        w.check_source()
        loose = overrides(w.data)
        require(loose == self.loose and self.read(loose) == self.index, "HKX changed externally; reopen")
        changes = {}
        for hit in hits:
            src = hit["source"]
            key, offset = identity(src)
            path = physical(w.data,key)
            original = path.read_bytes() if path.exists() else archive(key)
            require(digest(original) == self.index["hashes"][key], "Stale HKX bytes")
            span, = struct.unpack("<f", struct.pack("<f", record["span"]))
            raw = value - span if src["Relative"] else value
            if src["Kind"] == "annotation":
                require(raw <= record["Duration"], "Outside the source animation")
            require((src["Previous"] is None or raw >= src["Previous"]) and
                    (src["Next"] is None or raw <= src["Next"]), "Annotation crosses another key")
            require(original[offset:offset+4] == struct.pack("<f",src["Raw"]), "Wrong HKX time word")
            edited = original[:offset] + struct.pack("<f",raw) + original[offset+4:]
            if original != edited:
                changes[key] = original, edited
        edits = [dict(patch, Clip=c["Name"], Key=c["CacheIndex"], Index=i, Old=c["Events"][i]["Time"])
                 for c,i,_ in peers if struct.pack("<f",c["Events"][i]["Time"]) != struct.pack("<f",value)]
        if edits and mode == "Event":
            cache = helper("--patch-events", str(w.source), request=json.dumps(edits,allow_nan=False).encode())
            changes[CACHE] = w.source.read_bytes(), cache
        require(changes, "No representable HKX change")

        def verify(staged_files):
            mapping = loose | {k:str(v) for k,v in staged_files.items() if k != CACHE}
            after = self.read(mapping)
            expected = {identity(e["source"]) for e in hits}
            for c,i,_ in peers:
                found = {identity(e["source"]) for r in after["records"] if r["clip"] == c["Name"] and
                         r["project"] == patch["Project"] for e in r["occurrences"]
                         if e["name"] == c["Events"][i]["Name"] and near(e["time"], value)}
                require(found == expected, "HKX event readback failed")
        commit(w, dict(patch, Mode=mode, Owners=[c["Name"] for c,_,_ in peers]), changes, verify)
