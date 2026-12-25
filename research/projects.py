"""Compare the merged actor caches with Skyrim's own speed and root-motion samplers."""
import argparse
import json
import math
import re
import shutil
import struct
import subprocess

from preview import CONTACT, GAME, OUT, REPLAY, sandbox
from speed import test_cell
from verify import EXE, check_ledger, observe, require

PLAN = OUT / "projects.json"
RESULT = OUT / "projects.bin"


def f32(n):
    return struct.unpack("<f", struct.pack("<f", n))[0]


def half(n):
    return struct.unpack("<e", struct.pack("<e", f32(n)))[0]


def cases(project):
    for m in project["motions"]:
        ticks = {0.0, f32(m["duration"] + 0.1)}
        for channel in ("xyz", "quat"):
            start = 0
            for key in m[channel]:
                end = half(key[0])
                ticks.update((end, (start + end)/2, (start*3 + end)/4, (start + end*3)/4))
                start = end
        for name in m["names"]:
            yield m, name, sorted(ticks)


def request(projects, out):
    out.write(struct.pack("<II", 1, len(projects)))
    for p in projects:
        rows = list(cases(p))
        require(len(p["name"]) < 64, p["name"])
        out.write(struct.pack("<64sII", p["name"].encode("ascii"), len(p["queries"]), len(rows)))
        for q in p["queries"]:
            out.write(struct.pack("<Iff", q["state"], q["d"], q["y"]))
        for _, name, times in rows:
            require(0 < len(name) < 128, name)
            out.write(struct.pack(f"<128sI{len(times)}f", name.encode("ascii"), len(times), *times))


def monitor(va, command, pointer):
    for ident in (63823, 32578, 32579, 63306):
        bp = re.search(r"Breakpoint (\d+) at ", command(f"break *{va[ident]:#x}"))
        require(bp, f"Unresolved ID {ident}")
        response = command("cont", 90)
        require(f"Stopped on breakpoint {bp[1]} at " in response, response[-600:])
        stack = command("bt")
        if ident != 63306:
            require("measureProjects" in stack, stack[:700])
        print(f"Hit {ident} at {va[ident]:#x}")
        command(f"delete break {bp[1]}")


def capture():
    with PLAN.open("wb") as target:
        subprocess.run(["dotnet", str(REPLAY), str(EXE.parent / "Data"), "--projects"],
                       check=True, stdout=target)
    projects = json.loads(PLAN.read_bytes())["projects"]
    with sandbox() as session, test_cell(cell="QASmoke"):
        with (GAME / "hle-projects.in").open("xb") as out:
            request(projects, out)
        struct.pack_into("<I", session, CONTACT, 5)
        observe(check_ledger(), monitor, log_name="projects.log")
        require(session[16] == 1, f"Project probe status {session[16]}")
        shutil.copyfile(GAME / "hle-projects.out", RESULT)


def rotation(a, b, t):
    # 70836: normalized linear interpolation with a symmetric time correction.
    factor = (1 - 0.8227968811988831 * sum(x*y for x, y in zip(a, b)))**2 * 0.5854921936988831
    u = min(t, 1-t)
    u *= ((2*u - 3)*factor*u + 1 + factor)
    if t > 0.5:
        u = 1-u
    q = [x + (y-x)*u for x, y in zip(a, b)]
    length = math.hypot(*q)
    return [x/length for x in q]


def interpolate(keys, time, angular):
    start = 0
    a = [0, 0, 0, 1] if angular else [0, 0, 0]
    for key in keys:
        end = half(key[0])
        b = [f32(v) for v in key[1:]]
        if time <= end or key is keys[-1]:
            t = (min(time, end)-start)/(end-start) if end-start > 2**-23 else 1
            if angular:
                return rotation(a, b, t)
            return [(1-t)*x + t*y for x, y in zip(a, b)]
        start, a = end, b
    return a


def analyze(projects, source):
    def read(fmt):
        return struct.unpack(fmt, source.read(struct.calcsize(fmt)))

    report = []
    failures = []
    require(len(projects) == len({p["name"] for p in projects}) == 49, "Expected 49 stock projects")
    for p in projects:
        row = dict(name=p["name"], sets=p["sets"], output=p["output"], axis=p["axis"],
                   ladders=p["ladders"], behaviors=p["behaviors"],
                   states=p["states"], motions=len(p["motions"]), queries=len(p["queries"]),
                   curves=sum(e["headings"] for e in p["states"]), changed=0, clips=0, samples=0,
                   speedError=0, xyzError=0, quatError=0)
        report.append(row)
        for q in p["queries"]:
            value, = read("<f")
            require(math.isfinite(value) and math.isfinite(q["x"]), f"Invalid speed: {q}")
            error = abs(value-f32(q["x"]))
            row["changed"] += value != f32(q["y"])
            row["speedError"] = max(row["speedError"], error)
            if error:
                failures.append((p["name"], "speed", q, value))
        covered = set()
        for m, name, times in cases(p):
            found, = read("<I")
            require(found in (0, 1), "Invalid motion frame")
            if not found:
                failures.append((p["name"], "missing", name, m["key"]))
                continue
            row["clips"] += 1
            covered.add(m["key"])
            for time in times:
                values = read("<7f")
                require(all(map(math.isfinite, values)), f"Invalid motion: {name}")
                row["samples"] += 1
                # NiQuaternion is WXYZ; HKSK and the merged text are XYZW.
                for key, actual, tol in (("xyz", values[:3], 0.001), ("quat", values[4:]+values[3:4], 0.00001)):
                    predicted = interpolate(m[key], time, key == "quat")
                    err = math.dist(actual, predicted)
                    row[key+"Error"] = max(row[key+"Error"], err)
                    if err > tol:
                        failures.append((p["name"], key, name, m["key"], time, err, predicted, actual))
        if len(covered) != len(p["motions"]):
            failures.append((p["name"], "coverage", len(covered), len(p["motions"])))
        require(row["curves"] and row["motions"] and row["samples"], f"No measurements: {p['name']}")
    require(not source.read(1), "Unexpected trailing bytes")
    path = OUT / ("project-failures.json" if failures else "project-report.json")
    path.write_text(json.dumps(dict(projects=report, failures=failures), indent=2))
    print(len(report), "projects", {key: sum(row[key] for row in report) for key in
          ("sets", "curves", "queries", "changed", "motions", "clips", "samples")})
    print("Maximum errors:", {k: max(r[k] for r in report) for k in ("speedError", "xyzError", "quatError")})
    require(not failures, f"{len(failures)} failures; first: {failures[:2]}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    if not parser.parse_args().offline:
        capture()
    with RESULT.open("rb") as source:
        analyze(json.loads(PLAN.read_bytes())["projects"], source)
