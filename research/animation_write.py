"""Single-revision AnimationData authoring for a selected creature project."""
import argparse
import json
import math
from pathlib import Path
import struct

from preview import ANIMATION, ANIM_REQUEST, ANIM_COUNT, CAPACITY, DELTA, GAME, LIVE, LIVE_HEADER, LIVE_SIZE, LIVE_SOURCE
from speed_write import CacheWriter, existing, helper, rollback
from event_write import EventIndex, restore
from verify import EXE, require

FIELDS = ("Travel", "Playback", "Event", "Duration", "X", "Y", "Z", "Yaw", "EventSource", "EventCache")


def target(data):
    meshes = existing(data, "meshes")
    split = existing(meshes, "animationdata")
    require(not split.exists() or not any(p.suffix.lower() == ".txt" for p in split.rglob("*")),
            "Split AnimationData precedence not verified")
    return existing(meshes, "animationdatasinglefile.txt")


def text(value, limit):
    raw = value.encode("ascii")
    require(0 < len(raw) < limit and b"\0" not in raw, "Unsupported AnimationData name")
    return raw


class AnimationWriter(CacheWriter):
    resolve = staticmethod(target)
    archive = "--animation-bytes"
    label = "AnimationData"

    def __init__(self, data, history, project):
        super().__init__(data, history)
        self.project = json.loads(helper("--animation", str(self.source), project))
        self.clips = self.project["Clips"]
        self.moves = {m["CacheIndex"]: m for m in self.project["Movements"]}
        require(len(self.moves) == len(self.project["Movements"]) and
                len({c["Name"] for c in self.clips}) == len(self.clips), "Ambiguous project")
        self.events = EventIndex(self)

    def stage(self, trial=0):
        super().stage()
        self.events.stage(GAME / "Data")
        with (GAME / "hle-animation.bin").open("xb") as out:
            out.write(struct.pack("<32sII", text(self.project["Stem"], 32), len(self.clips), trial))
            for c in self.clips:
                m = self.moves.get(c["CacheIndex"], dict(Duration=0, XYZ=[], Quat=[]))
                out.write(struct.pack("<128si4f3I", text(c["Name"], 128), c["CacheIndex"], c["PlaybackSpeed"],
                                      c["CropStartTime"], c["CropEndTime"], m["Duration"],
                                      len(c["Events"]), len(m["XYZ"]), len(m["Quat"])))
                for i, event in enumerate(c["Events"]):
                    state, label = self.events.label(c,i)
                    out.write(struct.pack("<128sfI384s", text(event["Name"], 128), event["Time"],
                                          state, text(label,384)))
                for channel in ("XYZ", "Quat"):
                    for key in m[channel]:
                        require(all(map(math.isfinite, key)), "Nonfinite movement")
                        out.write(struct.pack(f"<{len(key)}f", *key))

    def save(self, request):
        state, revision, clip, field, index, old, value = ANIM_REQUEST.unpack(request)
        require(state == 2 and revision == self.revision == 0 and clip < len(self.clips) and field < len(FIELDS),
                "Stale or unknown animation edit")
        c = self.clips[clip]
        patch = dict(Project=self.project["Stem"], Clip=c["Name"], Key=c["CacheIndex"],
                     Field=FIELDS[field], Index=index, Old=old, Value=value)
        mode = patch["Field"]
        if mode.startswith("Event"):
            patch["Field"] = "Event"
            if mode != "EventCache":
                self.events.save(patch, c, mode)
                return "Saved HKX + cache" if mode == "Event" else "Saved HKX only"
        self.commit(patch, ["--patch-animation", str(self.source)])
        return "Saved cache only"

    def serve(self, session):
        return self.serve_one(session, ANIMATION, ANIM_REQUEST)

    def deltas(self, session):
        count, = struct.unpack_from("<I", session, ANIM_COUNT)
        require(count <= CAPACITY, "Animation delta overflow")
        for i in range(count):
            sample = DELTA.unpack_from(session, ANIM_COUNT+4+i*DELTA.size)
            ready, draw, form, clip, step, time, rate, weight, dt, scale = sample[:10]
            yaw, mirrored, contributors = sample[16:19]
            require(ready and clip < len(self.clips), "Incomplete motion sample")
            yield dict(draw=draw, actor=f"{form:08X}", clip=self.clips[clip]["Name"], time=time,
                        rate=rate, weight=weight, dt=dt, scale=scale, delta=sample[10:13], position=sample[13:16],
                        step=step, yaw=yaw, mirrored=bool(mirrored), contributors=contributors,
                        agent=sample[19:] if contributors else None)

    def frames(self, session):
        for slot in range(CAPACITY):
            at = LIVE + slot * LIVE_SIZE
            ready, actor, clip, binding, count, truncated, local, clock, duration, playback = LIVE_HEADER.unpack_from(session, at)
            if not ready:
                continue
            require(clip < len(self.clips) and count <= 24, "Invalid clip event frame")
            sources = []
            for i in range(count):
                kind, ident, flags, time, name = LIVE_SOURCE.unpack_from(session, at+LIVE_HEADER.size+i*LIVE_SOURCE.size)
                sources.append(dict(kind=("template", "clone", "annotation")[kind-1], id=ident,
                                    relative=bool(flags & 1), acyclic=bool(flags & 2), annotation=bool(flags & 4),
                                    time=time, name=name.partition(b"\0")[0].decode("utf8", "replace")))
            yield dict(seq=slot, actor=f"{actor:08X}", clip=self.clips[clip]["Name"], binding=binding,
                       local=local, clock=clock, duration=duration, playback=playback,
                       truncated=bool(truncated), sources=sources)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Restore the previous installed AnimationData revision.")
    parser.add_argument("--rollback", type=Path, required=True, metavar="JOURNAL")
    args = parser.parse_args()
    if "files" in json.loads(args.rollback.read_bytes()):
        restore(EXE.parent / "Data", args.rollback)
    else:
        rollback(EXE.parent / "Data", args.rollback, resolve=target, archive=AnimationWriter.archive)
    print("Restored AnimationData from", args.rollback)
