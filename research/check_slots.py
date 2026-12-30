"""Exercise two named Linux labs concurrently without launching Skyrim."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import selectors
import socket
import subprocess
import sys

from slot import PROFILE, ROOT, host_path


def worker(cell):
    from preview import EXE, GAME, sandbox, test_cell

    prefix = Path(os.environ["WINEPREFIX"])
    assert subprocess.call(["./skyrim-session.sh", "--slot", os.environ["SKYRIM_SLOT"], "true"]) == 0
    assert subprocess.call(["./skyrim-session.sh", "--slot", "other1" if os.environ["SKYRIM_SLOT"] != "other1"
                            else "other2", "true"], stderr=subprocess.DEVNULL) == 2
    with sandbox() as memory, test_cell(cell=cell), socket.socket(socket.AF_UNIX) as server:
        rect = tuple(map(int, os.getenv("SKYRIM_VIEW", "").split()))
        if rect:
            from slot_view import display
            for name in ("SkyrimPrefs.ini", "SkyrimCustom.ini"):
                ini_lines = (PROFILE / name).read_bytes().splitlines()
                for key, value in display(rect).items():
                    assert f"{key}={value}".encode() in ini_lines, (name, key)
        memory[4:4+len(cell)] = cell.encode()
        assert (GAME / EXE.name).samefile(EXE)
        stock = next((GAME / "Data").glob("*.bsa"))
        assert stock.is_symlink() and stock.samefile(EXE.parent / "Data" / stock.name)
        assert os.statvfs(stock).f_flag & os.ST_RDONLY
        # Only -crconly. This also stages the final per-game plugin.
        check = subprocess.check_output(["./debug-skse.sh", "check"], stderr=subprocess.STDOUT)
        assert b"productVersionStr = 1.7.104.0" in check, check
        plugin = GAME / "Data/SKSE/Plugins/HavokLiveEditor.dll"
        assert plugin.is_file() and not plugin.is_symlink()
        assert (PROFILE / "SKSE/skse64_loader.log").is_file()
        docs = subprocess.check_output(["wine", "reg", "query",
            r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders",
            "/v", "Personal"], text=True).split("REG_SZ")[-1].strip()
        ini = docs + r"\My Games\Skyrim Special Edition\SkyrimCustom.ini"
        path = GAME / "control.sock"
        server.bind(str(path))
        server.listen()
        server.settimeout(45)
        print(json.dumps(dict(path=str(host_path(path)), prefix=str(prefix), view=rect,
                              pidns=os.readlink("/proc/self/ns/pid"))), flush=True)
        if not sys.stdin.readline():
            return  # Parent failed before the barrier. Unwind both contexts.
        conn, _ = server.accept()
        with conn:
            data = subprocess.check_output(["wine", "cmd", "/c", "type", ini], text=True)
            assert f"sStartingCell={cell}\n" in data
            conn.sendall(memory[4:4+len(cell)])


def check(a, b):
    assert a != b
    wrapper = "./skyrim-session.sh"
    cells = ("QASmoke", "WhiterunBanneredMare")
    with ExitStack() as stack:
        ready = stack.enter_context(selectors.DefaultSelector())
        workers = []
        for name, cell in zip((a, b), cells):
            p = stack.enter_context(subprocess.Popen(
                [wrapper, "--try", "--slot", name, sys.executable, "-B", __file__, "--worker", cell],
                cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE))
            workers.append(p)
            ready.register(p.stdout, selectors.EVENT_READ, cell)
        labs = {}
        while ready.get_map():
            events = ready.select(90)
            assert events, "Slot startup timed out"
            for key, _ in events:
                line = key.fileobj.readline()
                assert line, f"{key.data} exited before the barrier"
                labs[key.data] = json.loads(line)
                ready.unregister(key.fileobj)
        for field in ("prefix", "pidns", "path"):
            assert len({lab[field] for lab in labs.values()}) == 2, field
        first, second = [lab["view"] for lab in labs.values()]
        if first or second:
            x, y, w, h = first
            x2, y2, width, height = second
            assert w*9 == h*16 and (w, h) == (width, height)
            assert abs(x-x2) >= w or abs(y-y2) >= h
        for args in ([], ["--slot", a], ["--slot", b]):
            assert subprocess.call([wrapper, "--try", *args, "true"], cwd=ROOT) == 75
        for cell, p in zip(cells, workers):
            lab = labs[cell]
            path = Path(lab["path"])
            with (path.parent / "hle-session.bin").open("rb") as f:
                assert f.read(4+len(cell)) == b"HLEJ" + cell.encode()
            with socket.socket(socket.AF_UNIX) as client:
                client.settimeout(30)
                client.connect(str(path))
                p.stdin.write(b"ready\n")
                p.stdin.flush()
                assert client.recv(64, socket.MSG_WAITALL) == cell.encode()
        for p in workers:
            assert p.wait(timeout=30) == 0
        for lab in labs.values():
            assert not Path(lab["path"]).parent.exists()
        print(json.dumps(labs, indent=2))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3 or (sys.argv[1] != "--worker" and os.getenv("SKYRIM_RUNTIME_LOCKED")):
        sys.exit("Run outside a session: python3 -B HavokLiveEditor/research/check_slots.py NAME1 NAME2")
    if sys.argv[1] == "--worker":
        assert os.environ["SKYRIM_SLOT"]
        worker(sys.argv[2])
    else:
        check(*sys.argv[1:])
