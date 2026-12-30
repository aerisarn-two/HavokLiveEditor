"""Trace Skyrim's speed sampler under WineDbg in a temporary test cell."""
import argparse
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import re
import struct

from verify import BUILD, check_ledger, observe, require


@contextmanager
def test_cell(loose=False, *, cell="WhiterunBanneredMare", gait=False, fixed_step=False, save_name=None):
    require(cell in ("WhiterunBanneredMare", "QASmoke", "PurewaterRun01"), "Unsupported test cell")
    folder = Path.home() / "Documents/My Games/Skyrim Special Edition"
    ini = folder / "SkyrimCustom.ini"
    require(not any(f.name.lower() == ini.name.lower() for f in folder.iterdir()),
            "Existing SkyrimCustom.ini: use --manual for an interactive session")
    display = "bFull Screen=0\nbBorderless=0\niSize W=960\niSize H=540"
    if os.getenv("SKYRIM_SLOT") and os.getenv("SKYRIM_VIEW"):
        from slot_view import display as view_settings
        values = view_settings(tuple(map(int, os.environ["SKYRIM_VIEW"].split())))
        display = "\n".join(f"{key}={value}" for key, value in values.items())
    settings = f"""[General]
sStartingCell={cell}
sIntroSequence=
bAlwaysActive=1
[Display]
{display}
[MAIN]
bSaveOnTravel=0
bSaveOnWait=0
bSaveOnRest=0
bSaveOnPause=0
"""
    if fixed_step:
        settings = settings.replace("sIntroSequence=", "iFPSClamp=60\nsIntroSequence=")
    if save_name:
        require(re.fullmatch("HLEGraph[0-9a-f]{16}",save_name) and not list(folder.rglob(save_name+"*")),
                "Expected a new disposable save")
        saves = folder/save_name
        settings = settings.replace("sIntroSequence=",f"sLocalSavePath={save_name}\\\nsIntroSequence=")
    if loose:
        settings += "[Archive]\nbInvalidateOlderFiles=1\nsResourceDataDirsFinal=\n"
    if gait:
        settings += "[Animation]\nbAnimInterpEnable=0\nfMaxFrameCounterDifferenceToConsiderVisible=100000.0\n"
    settings = settings.replace("\n", "\r\n").encode()
    with ini.open("xb") as f:
        f.write(settings)
    created = False
    try:
        if save_name:
            saves.mkdir()
            created = True
        yield
    finally:
        if ini.exists() and ini.read_bytes() == settings:
            ini.unlink()
        if created and saves.is_dir() and not saves.is_symlink():
            for path in saves.glob(save_name+"*"):
                if path.stem in (save_name,save_name+"Private") and path.suffix.lower() in (".skse",".ess"):
                    path.unlink()
            if not any(saves.iterdir()):
                saves.rmdir()


def trace(va, command, pointer, count, timeout, moving):
    def reg(name):
        return int(command(f"print ${name}").strip(), 16)

    def words(address, n):
        output = command(f"x/{n}x {address:#x}")
        values = [int(x, 16) for line in output.splitlines()
                  for x in re.findall(r"\b[0-9a-f]{8}\b", line.rpartition(":")[2])]
        require(len(values) == n, f"Bad read: {output}")
        return struct.pack(f"<{n}I", *values)

    def breakpoint(address):
        bp = re.search(r"Breakpoint (\d+) at ", command(f"break *{address:#x}"))
        require(bp, f"No breakpoint at {address:#x}")
        if moving:
            response = command(f"condition {bp[1]} (*(int*)($rbx+0x58) & 0x7fffffff) != 0")
            require(not response.strip(), f"Breakpoint condition failed: {response}")
        return int(bp[1])

    def resume():
        result = command("cont", timeout)
        hit = re.search(r"Stopped on breakpoint (\d+) at ", result)
        if not hit:
            command("bt")
            raise RuntimeError(result[-600:])
        return int(hit[1])

    entry = breakpoint(va[63823])
    after_store = breakpoint(va[63306] + 0x75)
    pending = {}
    output = BUILD / "havok-live" / ("moving.jsonl" if moving else "speed.jsonl")
    with output.open("w") as stream:
        for _ in range(12 * count + 20):
            hit = resume()
            modifier = reg("rbx")
            if hit == entry:
                if not stream.tell():
                    command("bt")
                stack = reg("rsp")
                require(pointer(stack) == va[63306] + 0x70, "Unknown speed query caller")
                require(reg("rcx") == va[402602], "Unexpected speed database")
                context = reg("rdx")
                state, direction, goal = struct.unpack("<iff", words(modifier + 0x50, 3))
                require(not moving or goal != 0, "Conditional stop ignored")
                require(reg("r8") & 0xffffffff == state & 0xffffffff and
                        words(stack + 0x28, 1) == struct.pack("<f", goal), "Input mismatch")
                pending[stack + 8, modifier] = (context, state, direction, goal)
                continue
            require(hit == after_store, f"Unexpected stop {hit}")
            pair = pending.pop((reg("rsp"), modifier), None)
            if not pair:
                continue
            context, state, direction, goal = pair
            stored = words(modifier + 0x50, 4)
            if stored[:12] != struct.pack("<iff", state, direction, goal) or reg("rdi") != context:
                continue
            sampled, = struct.unpack_from("<f", stored, 12)
            require(all(map(math.isfinite, (direction, goal, sampled))), "Non-finite query")
            character = pointer(context)
            graph = pointer(character + 0x58)
            require(graph and pointer(graph) == va[220287], f"Unknown graph {graph:#x}")
            wrapper = pointer(graph + 0x30)
            require(wrapper and pointer(wrapper) == va[232870], f"Unknown wrapper {wrapper:#x}")
            require(wrapper + 0xc0 == character and pointer(wrapper + 0x208) == graph,
                    "Inconsistent character/graph relationship")
            actor = pointer(wrapper + 0x210)
            player = actor == pointer(va[403521])
            require(actor and pointer(actor) == va[208040 if player else 207886], "Unexpected actor vtable")
            form, _, kind, _ = struct.unpack("<IHBB", words(actor + 0x14, 2))
            require(kind == 0x3e and (form == 0x14) == player, "Unexpected actor identity")
            project_ptr = pointer(wrapper + 0x1f0)
            project = words(project_ptr, 16).split(b"\0", 1)[0].decode("ascii")
            position = struct.unpack("<fff", words(actor + 0x54, 3))
            camera = pointer(va[400802])
            view = None
            if camera:
                current = pointer(camera + 0x28)
                for slot, name in [(0, "first"), (9, "third")]:
                    if current and current == pointer(camera + 0xb8 + slot * 8):
                        view = name
            row = dict(form=f"{form:08X}", player=player, project=project, camera=view,
                       state=state, direction=direction, goal=goal, sampled=sampled,
                       enabled=bool(words(va[385983], 1)[0]), position=position)
            stream.write(json.dumps(row) + "\n")
            stream.flush()
            print(row, flush=True)
            count -= 1
            if not count:
                return
    raise RuntimeError("Too many unpaired stops")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manual", action="store_true", help="enter gameplay manually instead of using a test cell")
    parser.add_argument("--moving", action="store_true", help="only stop for nonzero speed requests")
    parser.add_argument("--count", type=int, default=8)
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()
    require(args.count > 0 and args.timeout > 0, "Use positive limits")
    addresses = check_ledger()
    def run():
        observe(addresses, lambda *params: trace(*params, args.count, args.timeout, args.moving))
    if args.manual:
        run()
    else:
        with test_cell():
            run()
