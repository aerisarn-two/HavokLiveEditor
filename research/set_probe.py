"""Observe animation set consumers during a disposable HorseProject replay."""
import argparse
import hashlib
import json
import re
import struct
from tempfile import TemporaryDirectory
from pathlib import Path

from animation_write import AnimationWriter
from contact import decode, stage_curves
from creatures import select
from preview import ACTOR, CONTACT, GAME, OUT, ROSTER, TRIAL, sandbox
from speed import test_cell
from speed_write import helper
from verify import check_ledger, observe, require

ATTACK = [922044538, 7891816, 2682081315]  # horse/animations/attack2.hkx
CHICKEN = [329189360, 7891816, 2725300844]  # ambient/chicken/animations/aggrowarning1.hkx


def fixture(mode):
    source = helper("--set-fixture", mode)
    if mode != "stock":
        path = GAME/"Data/meshes/animationsetdatasinglefile.txt"
        path.parent.mkdir(exist_ok=True)
        with path.open("xb") as f:
            f.write(source)
    return hashlib.sha256(source).hexdigest()


def trace(va, command, pointer, session):
    def reg(name):
        return int(command(f"print ${name}").strip(), 16)

    def word(address):
        return pointer(address) & 0xffffffff

    def text(address):
        p = pointer(address)
        return command(f"x/s {p:#x}").strip() if p else ""

    def resource(p):
        return [word(p+i) for i in (0, 4, 8)]

    def hand_inputs(variables):
        count = word(variables+0x18)
        require(count in (0, 2), "Unexpected hand input count")
        pairs = pointer(variables+8)
        return {text(pairs+i):word(pairs+i+8) for i in range(0, count*16, 16)}

    def race_attacks(graph):
        actor = pointer(graph+0x210)
        require(actor and pointer(actor) == va[207886], "Unexpected horse holder")
        race = pointer(actor+0x1f8)
        require(race and pointer(race) == va[195941], "Unexpected race")
        maps = {pointer(race+0x2d0+i) for i in (0, 8) if text(race+0x248+i) == "HorseProject"}
        require(len(maps) == 1, "Expected one shared horse attack map")
        table, = maps
        require(table and word(table+0x1c) <= 512, "Unexpected race map capacity")
        entries = pointer(table+0x38)
        attacks = []
        index = None
        for i in range(word(table+0x1c)):
            slot = entries+i*24
            if not pointer(slot+16) or word(slot) != 0:
                continue
            array = pointer(slot+8)
            require(array and word(array+16) <= 32, "Unexpected unarmed attack count")
            # Compare the live array address to each set's embedded attack array.
            require(horse_sets, "Missing horse graph selection")
            start, count = horse_sets
            index, offset = divmod(array-start-0x70, 0x88)
            require(not offset and 0 <= index < count, "Race map points outside HorseProject")
            for j in range(word(array+16)):
                entry = pointer(array)+j*24
                attacks.append(dict(event=text(entry), moving=bool(word(entry+16) & 255)))
        return index, attacks

    probes = {}
    def watch(key, offset=0):
        bp = re.search(r"Breakpoint (\d+) at ", command(f"break *{va[key]+offset:#x}"))
        require(bp, f"Cannot watch {key}")
        probes[bp[1]] = key

    def remove(bp):
        command(f"delete break {bp}")
        del probes[bp]

    require(word(va[402580]) == 1, "Missing fallback file")
    fallback = resource(pointer(va[402578]))
    require(fallback == CHICKEN, "Unexpected first stock file ID")
    bootstrap_loader = bool(pointer(va[401579]))
    print("Fallback", fallback, "permanent limit", word(va[385995]))
    for key in (32629, 63981, 63989, 63968, 63969, 63970, 50790):
        watch(key)
    watch(32633, 0x18d)  # 63615 returned AL. A failed read leaves the output stale.
    watch(43625, 0x239)  # 32628 returned AL; R14 holds the cumulative list.
    watch(32652, 0x15d)  # EAX immediately after SelectAnimationSetIndex
    records = []
    seen = set()
    horse_sets = None
    for _ in range(220):
        response = command("cont", 80)
        bp = re.search(r"Stopped on breakpoint (\d+) at ", response)
        require(bp and bp[1] in probes, response[-500:])
        key = probes[bp[1]]
        if key == 50790:
            if session[CONTACT+4]:
                require(text(va[400294]).lower() == "hitframe", "Unexpected prediction event")
                return dict(fallback=fallback, bootstrapLoader=bootstrap_loader, records=records)
            continue
        row = dict(id=key)
        if key == 63989:
            if resource(reg("rdx")) != ATTACK:
                continue
            row.update(file=ATTACK)
            require(pointer(reg("rsp")) == va[63981]+0xea, "Unexpected demand caller")
            remove(bp[1])
        elif key == 32633:
            row.update(project=text(pointer(reg("r14"))+0x1f0), variable=text(reg("rbx")),
                       value=word(reg("rsp")+0x80) if reg("rax") & 255 else None)
        elif key == 32652:
            row.update(project=text(reg("rbp")+0x1f0), event=text(reg("r12")),
                       index=reg("rax") & 0xffffffff, sets=word(reg("rbx")+16))
            if row["index"] == 0xffffffff:
                row["index"] = None
            if row["project"] == "HorseProject":
                horse_sets = pointer(reg("rbx")), row["sets"]
        elif key == 43625:
            row.update(project=text(reg("r15")), event=text(reg("rbp")-0x19),
                       match=bool(reg("rax") & 0xff), total=word(reg("r14")+0x18),
                       hands=hand_inputs(reg("rbp")-0x39))
        elif key == 32629:
            row.update(project=text(reg("rdx")))
            row["hands"] = hand_inputs(reg("r8"))
            require(len(row["hands"]) == 2, "Unexpected race hand inputs")
            remove(bp[1])
        elif key == 63981:
            if key not in seen:
                require(pointer(va[401579]) == pointer(va[407512]) == reg("rcx") and
                        pointer(reg("rcx")) == va[232940], "Unexpected clip loader")
            graph = pointer(pointer(pointer(reg("rdx"))+0x58)+0x30)
            row.update(project=text(graph+0x1f0), binding=word(reg("r8")+0x70) & 0xffff)
            if row["project"].casefold() == "horseproject" and row["binding"] == 1:
                table = pointer(graph+0x200)
                require(word(table+0x50) > 1, "Missing Attack2 binding")
                row["file"] = resource(pointer(table+0x40)+0x20)
                require(row["file"] == ATTACK, "Unexpected character binding")
                row["raceIndex"], row["unarmed"] = race_attacks(graph)
                remove(bp[1])
                command("bt")
            elif key in seen:
                continue
        else:
            files = reg("r8")
            count = word(files+0x18)
            row.update(count=count, first=resource(pointer(files+8)) if count else None)
        if key not in seen:
            command("bt")
            seen.add(key)
        if row not in records:
            print(row)
        records.append(row)
    raise RuntimeError("Too many set requests")


def capture(mode):
    name = "set-"+mode
    rvas = check_ledger()
    with sandbox() as session, test_cell(loose=mode != "stock", cell="QASmoke", gait=True), TemporaryDirectory(dir=OUT) as tmp:
        writer = AnimationWriter(Path(tmp)/"Data", Path(tmp)/"history", "HorseProject")
        writer.stage(2)
        actor, = [a for a in select(stage_curves()) if a["project"] == "HorseProject"]
        local, master = actor["form"].split(":")
        struct.pack_into("<I", session, CONTACT, 7)
        struct.pack_into("<I", session, CONTACT+TRIAL.size-4, 2436)
        for i in range(2):
            ACTOR.pack_into(session, ROSTER+i*ACTOR.size, int(local, 16), master.encode())
        report = dict(sha256=fixture(mode))
        observe(rvas, lambda *args: report.update(trace(*args, session)), log_name=name+".log")
        _, data = decode(session)
        frames = {f["seq"]:f for f in writer.frames(session) if f["clip"] == "Attack2"}
        report["events"] = [dict(t, actor=frames[t["seq"]]["actor"], local=frames[t["seq"]]["local"])
                            for t in data["tags"] if t["tag"] == "HitFrame" and t["seq"] in frames]
        (OUT/(name+".json")).write_text(json.dumps(report, indent=2))


def select_set(sets, event, supplied, graph=None):
    """Replay 32633 for the observed requests. None means a miss, before caller fallbacks."""
    variables_only = not event and bool(supplied)
    for candidate in sets:
        ranges = candidate["variables"]
        if variables_only:
            if not ranges:
                continue
        elif not any(event.casefold() == key.casefold() for key in candidate["events"] or [""]):
            continue
        for condition in ranges:
            name = condition["Name"]
            if name in supplied:
                value = supplied[name]
            elif graph is not None:
                require(name in graph, f"Missing graph read for {name}")
                value = graph[name]  # Failed read is distinct from a successful zero.
            elif variables_only and candidate["attacks"]:
                value = condition["Min"]
            else:
                break
            if value is None or not condition["Min"] <= value <= condition["Max"]:
                break
        else:
            return candidate["runtime"]
    return None


def verify(mode):
    report = json.loads((OUT/f"set-{mode}.json").read_bytes())
    index = json.loads(helper("--set-index", mode))
    require(report["sha256"] == index["sha256"], "Capture and cache differ")
    records = report["records"]
    loaded = {k:[s for s in v if s["runtime"] is not None] for k, v in index["projects"].items()}
    reads = {}
    for r in records:
        project = r.get("project")
        if r["id"] == 32633:
            reads.setdefault(project, {})[r["variable"]] = r["value"]
        elif r["id"] == 32652:
            sets = loaded[project]
            require(len(sets) == r["sets"], f"Wrong set count: {r}")
            selected = select_set(sets, r["event"], {}, reads.pop(project, {}))
            require(selected == r["index"], f"Expected graph set {selected}: {r}")
        elif r["id"] == 43625:
            selected = select_set(loaded[project], r["event"], r["hands"])
            require((selected is not None) == r["match"], f"Expected queued set {selected}: {r}")
    hits = report["events"]
    require(len(hits) == len({t["actor"] for t in hits}) == 2, "Missing HitFrame")
    base_count = 51 if mode == "stock" else 50
    queued = mode in ("split", "hands", "paired")
    graph_index = {"split": 1, "paired": 2}.get(mode)
    horse = [r for r in records if r.get("project") == "HorseProject"]
    clip, = [r for r in horse if r["id"] == 63981 and r.get("file") == ATTACK]
    sets = loaded["HorseProject"]
    unarmed = {"iLeftHandType": 0, "iRightHandType": 0}
    race = select_set(sets, "", unarmed)
    if race is None and len(sets) == 1:
        race = 0
    expected = sets[race]["attacks"] if race is not None else []
    require(clip["raceIndex"] == race and clip["unarmed"] ==
            [dict(event=a["EventName"], moving=a["MovingAttack"] > 0) for a in expected],
            "Unexpected race attacks")
    require(any(r["id"] == 43625 and r["event"] == "combatStanceStart" and r["match"] == queued
                and r["hands"] == unarmed and r["total"] == base_count+queued for r in horse),
            "Unexpected queued Draw lookup")
    require(any(r["id"] == 32652 and r["event"] == "combatStanceStart" and r["index"] == graph_index
                for r in horse), "Unexpected graph Draw lookup")
    require(any(r["id"] == 63970 and r["count"] == base_count and r["first"][2] == ATTACK[2]
                for r in records), "Wrong horse preload list")
    draw = None if mode == "hands" else ATTACK if queued else CHICKEN
    require(any(r["id"] == 63970 and r["count"] == int(draw is not None) and r["first"] == draw
                for r in records), "Unexpected Draw file")
    demand = any(r["id"] == 63989 for r in records)
    require(demand == (mode in ("omit", "hands")), "Unexpected Attack2 demand")
    print(mode, report["sha256"], "race", race, "graph", graph_index, "demand", demand, hits)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["stock", "omit", "split", "hands", "paired"], nargs="?", default="stock",
                        help="stock, omit Attack2, split its file, gate Draw on hands, or pair it with an ungated set")
    parser.add_argument("--offline", action="store_true", help="check the saved trace against HKSK")
    args = parser.parse_args()
    if not args.offline:
        capture(args.mode)
    verify(args.mode)
