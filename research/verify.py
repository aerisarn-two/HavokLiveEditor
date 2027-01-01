"""Verify the AE ledger offline, optionally observing a disposable SKSE startup."""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import re
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BUILD = ROOT / "build"
EXE = Path.home() / ".local/share/Steam/steamapps/common/Skyrim Special Edition/SkyrimSE.exe.unpacked.exe"
DB = BUILD / "commonlib-debug/Data/SKSE/Plugins/versionlib-1-7-104-0.bin"
sys.path.insert(0, str(ROOT / "HKSK/tools/exe-re"))
from pe import PE


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


SLOTS = [(232717, 5, 63306), (232884, 1, 63823), (220287, 5, 58329),
         (232742, 0, 63411), (232870, 0, 63758), (220287, 0, 58394),
         (207892, 5, 37979), (207892, 7, 37982), (207892, 8, 37983), (207892, 9, 20113),
         (207892, 10, 37984), (207892, 11, 37980), (207892, 13, 37987),
         (207549,1,38330), (207551,1,38331), (207553,1,38327), (207555,1,38329),
         (207557,1,38325), (207559,1,38333), (207561,1,38328), (207563,1,38334),
         (207565,1,38326), (207567,1,38324), (207569,1,38335), (207571,1,38332),
         (220287, 4, 58328), (220287, 7, 58331), (207892, 2, 38046),
         (207886, 0x89, 37267), (207886, 0x6b, 19728), (207886, 0x6c, 37178),
         (226812, 5, 59335), (226812, 6, 59336), (226738, 0x17, 59952), (226226, 3, 59510),
         (233268, 4, 65509), (233278, 4, 65539),
         (233315, 3, 65605), (233315, 4, 65606), (233268, 13, 64333), (233278, 13, 64333),
         (207886, 0xa9, 37309),
         (226277, 5, 59522), (226785, 5, 59253),
         (232610, 4, 63048), (232610, 5, 63050), (232610, 7, 63049),
         (226277, 0x17, 59528), (226785, 0x17, 59257), (208584, 3, 42246),
         (195269, 6, 23724), (208383, 2, 41996), (208052, 8, 38029), (207898, 8, 38029),
         (187150, 25, 13106), (187154, 25, 13106), (187159, 25, 13106),
         (205883, 20, 34344), (206145, 20, 35091), (208291, 1, 41694),
         (195941, 19, 25303), (208285, 19, 41716),
         (207517, 3, 38047), (207892, 3, 38047), (208046, 3, 38047),
         (207517, 6, 37981), (207892, 6, 37981), (208046, 6, 37981), (190265, 6, 20033),
         (232940, 1, 63981), (232940, 2, 63982), (232940, 3, 63983), (207580, 1, 38279),
         (208285, 18, 41715), (207805, 1, 39689), (207816, 1, 39762), (207865, 1, 40110),
         (207517, 16, 38052), (207892, 16, 38052), (208046, 16, 38052),
         (207892, 17, 38051), (207892, 18, 38050),
         (213789, 2, 49199), (212595, 2, 47861), (212569, 2, 47860), (212569, 7, 47873),
         (213763, 2, 49198), (213763, 6, 49210), (213763, 7, 49207),
         (207896, 1, 38462), (207896, 4, 38465),
         (208044, 1, 37997), (220355, 3, 59458), (207890, 1, 37997), (207892, 1, 38048)]


def check_ledger():
    pe = PE(EXE)
    require(hashlib.sha256(pe.d).hexdigest() == "30af638e6b0fa0d310985eb71e97e77bd5a0c3b22a6bf47baffcd59ed1a12ac7",
            "Unrecognized PE; reverify for this runtime")
    db = DB.read_bytes()
    require(hashlib.sha256(db).hexdigest() == "8aab3dd251d135b849bd983f86a4a205c920fa3e81f8e30c0e63ccfef9423842",
            "Expected the verified 1.7.104 v13 database")
    with (BUILD / "offsets-1-7-104.0.csv").open() as source:
        offsets = {int(row["aeid"]): int(row["ae_addr"], 16) for row in csv.DictReader(source)}
    with (HERE / "ae-1.7.104.tsv").open() as source:
        rows = list(csv.DictReader(source, delimiter="\t"))
    rvas = {}
    for row in rows:
        key, rva = int(row["id"]), int(row["rva"], 16)
        require(key not in rvas and rva == offsets[key] == struct.unpack_from("<I", db, 96 + 4 * key)[0],
                f"Duplicate or mismatched AE ID {key}")
        if row["kind"] == "vtable":
            require(pe.image_base + rva in pe.rtti_vftables(row["name"]), f"RTTI mismatch: {row}")
        rvas[key] = rva
    rng=pe.va2off(pe.image_base+rvas[59406]+0x149)
    require(pe.d[rng:rng+27]==bytes.fromhex(
        "49 8b 4c 24 78 41 8d 57 ff 0f 57 d2 69 41 04 0d 66 19 00 05 5f f3 6e 3c 89 41 04"),
        "Unexpected graph RNG offset or state update")
    for table, index, function in SLOTS:
        require(pe.qword(pe.image_base + rvas[table] + 8 * index) == pe.image_base + rvas[function],
                f"Unexpected function in {table} slot {index}")
    lookup = pe.image_base + rvas[63948]
    recursive = pe.va2off(lookup + 0x10b)
    require(pe.d[recursive:recursive+5]==bytes.fromhex("e8 f0 fe ff ff"),
            "Unexpected nested behavior lookup call")
    for caller,delta,callee in ((24602,0xbf,24570),(24570,0x10e,24570),
                                (24570,0x37,29889),(39281,0x1c2,39256)):
        site=rvas[caller]+delta
        at=pe.va2off(pe.image_base+site)
        require(pe.d[at:at+5]==b"\xe8"+struct.pack("<i",rvas[callee]-site-5),
                f"Unexpected IDLE dispatch {caller}+{delta:x}")
    tables = sum(row["kind"] == "vtable" for row in rows)
    print(f"Verified {len(rows)} AE IDs, {tables} RTTI tables and {len(SLOTS)} dispatch slots")
    return rvas


def observe(rvas, on_ready=None, *, log_name=None):
    from pexpect.fdpexpect import fdspawn

    require(os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY"), "A desktop display is required")
    log = BUILD / "havok-live" / (log_name or ("speed.log" if on_ready else "cache-startup.log"))
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("w") as stream:
        proc = subprocess.Popen(["./debug-skse.sh", "runtime"], cwd=ROOT, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        dbg = fdspawn(proc.stdout, encoding="utf-8", codec_errors="replace", timeout=30, logfile=stream)

        def command(text, timeout=30):
            stream.write(text + "\n")
            proc.stdin.write((text + "\n").encode())
            proc.stdin.flush()
            dbg.expect_exact("Wine-dbg>", timeout=timeout)
            return dbg.before

        def stop(symbol):
            bp = re.search(r"Breakpoint (\d+) at ", command("break " + symbol))
            require(bp, f"Unresolved {symbol}; see {log}")
            require(f"Stopped on breakpoint {bp[1]} at " in command("cont"), f"Missed {symbol}; see {log}")
            command("bt")
            print("Hit", symbol)
            return bp[1]

        def pointer(address):
            words = re.search(r":\s+([0-9a-f]{8})\s+([0-9a-f]{8})", command(f"x/2x {address:#x}"))
            require(words, f"Failed to read {address:#x}")
            return int(words[2] + words[1], 16)

        try:
            dbg.expect_exact("Wine-dbg>")
            stop("SKSE64_Initialize")
            module = re.search(r"PE\s+([0-9a-f]+)-[^\n]*skyrimse\.exe\.unpacked", command("info share"), re.I)
            require(module, "Cannot identify Skyrim module base")
            base = int(module[1], 16)
            va = {key: base + rva for key, rva in rvas.items()}
            for ctor, storage in [(32571, 402601), (32624, 402600), (63820, 402602)]:
                stop(f"*{va[ctor]:#x}")
                require(int(command("print $rcx").strip(), 16) == va[storage], f"Wrong storage for {ctor}")
            reader = stop(f"*{va[65209]:#x}")
            require(pointer(int(command("print $rsp").strip(), 16)) == va[63820] + 0x2ca,
                    "Unexpected speed project reader caller")
            command(f"delete break {reader}")
            # Next instruction after publishing the speed interface in the pinned PE.
            stop(f"*{va[32719] + 0xef:#x}")
            for key, target in [(401553, 402601), (401554, 402600), (402596, 402602),
                                (409304, 402602), (402602, 232884)]:
                require(pointer(va[key]) == va[target], f"Unexpected pointer at {key}")
            for table, index, function in SLOTS:
                require(pointer(va[table] + 8 * index) == va[function], f"Changed slot {table}:{index}")
            print("Live manager pointers and dispatch slots verified")
            if on_ready:
                on_ready(va, command, pointer)
        finally:
            if proc.poll() is None:
                try:
                    proc.stdin.write(b"kill\nquit\n")
                    proc.stdin.close()
                except BrokenPipeError:
                    pass
                try:
                    proc.wait(timeout=6)
                except subprocess.TimeoutExpired:
                    proc.terminate()
                    raise RuntimeError("WineDbg did not exit; inspect the dedicated prefix before retrying")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="start and end a disposable display-backed session")
    args = parser.parse_args()
    addresses = check_ledger()
    if args.live:
        observe(addresses)
