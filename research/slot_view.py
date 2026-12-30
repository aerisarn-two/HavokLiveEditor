"""Lease one cell of the primary monitor for the lifetime of a named lab."""
import fcntl
import os
import re
import subprocess
import sys


def workarea(monitors, properties):
    displays = re.findall(r"^\s*\d+:\s+(\S+)\s+(\d+)/\d+x(\d+)/\d+([+-]\d+)([+-]\d+)",
                          monitors, re.M)
    if not displays:
        raise ValueError("No active monitor")
    primary = next((d for d in displays if "*" in d[0]), displays[0])
    w, h, x, y = map(int, primary[1:])
    props = dict(line.split(" = ", 1) for line in properties.splitlines() if " = " in line)
    index = int(props.get("_NET_CURRENT_DESKTOP(CARDINAL)", "0")) * 4
    rect = props.get("_NET_WORKAREA(CARDINAL)", "").split(",")[index:index+4]
    if len(rect) == 4:
        a, b, width, height = map(int, rect)
        right, bottom = min(x+w, a+width), min(y+h, b+height)
        x, y = max(x, a), max(y, b)
        w, h = right-x, bottom-y
    if min(w, h) <= 0:
        raise ValueError("Empty primary work area")
    return x, y, w, h


def cell(area, number):
    x, y, w, h = area
    # Even framebuffer dimensions, exact 16:9, leave panel and odd pixels out.
    scale = min(w//64, h//36)
    if not scale:
        raise ValueError("No usable quadrant")
    width, height = 32*scale, 18*scale
    row, col = divmod(number-1, 2)
    return (x+col*(w//2)+(w//2-width)//2, y+row*(h//2)+(h//2-height)//2, width, height)


def lease(name, stack):
    choice = os.getenv("SKYRIM_QUADRANT", "auto")
    if choice == "off":
        return None
    if choice not in ("auto", "1", "2", "3", "4"):
        raise SystemExit("SKYRIM_QUADRANT: auto, 1..4 or off")
    try:
        def read(*cmd):
            return subprocess.check_output(cmd, text=True, timeout=3)
        area = workarea(read("xrandr", "--listmonitors"),
                        read("xprop", "-root", "_NET_WORKAREA", "_NET_CURRENT_DESKTOP"))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        if choice != "auto":
            raise SystemExit(f"Cannot determine monitor: {error}") from error
        print(f"Slot {name}: no grid ({error})", file=sys.stderr)
        return None
    if choice == "auto":
        preferred = 1+"abcd".index(name[-1]) if re.fullmatch("lab-[a-d]", name) else 1
        order = [preferred, *(i for i in range(1, 5) if i != preferred)]
    else:
        order = [int(choice)]
    for number in order:
        lock = stack.enter_context(open(f"/tmp/opencode/skyrim-quadrant-{number}.lock", "a"))
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            continue
        return number, cell(area, number)
    print(f"Slot {name}: quadrant busy ({choice})", file=sys.stderr)
    raise SystemExit(75)


def display(rect):
    x, y, width, height = rect
    return {"bFull Screen": 0, "bBorderless": 1, "iSize W": width, "iSize H": height,
            "iLocation X": x, "iLocation Y": y}


def preferences(profile, dest, rect):
    # Only the disposable bind mount changes. Preserve unrelated bytes, even
    # non-UTF8 device names, and never write through a link in Documents.
    files = [p for p in profile.iterdir() if p.name.lower() == "skyrimprefs.ini"]
    if len(files) != 1 or files[0].is_symlink():
        raise SystemExit("Expected one private SkyrimPrefs.ini")
    source = files[0]
    lines = source.read_bytes().decode("latin1").splitlines(keepends=True)
    settings = display(rect)
    keys = {key.lower() for key in settings}
    out = []
    section = False
    count = 0
    for line in lines:
        if line.strip().startswith("["):
            section = line.strip().lower() == "[display]"
            if section:
                count += 1
                out.append(line.rstrip("\r\n")+"\r\n")
                out.extend(f"{k}={v}\r\n" for k, v in settings.items())
                continue
        if not section or line.partition("=")[0].strip().lower() not in keys:
            out.append(line)
    if count != 1:
        raise SystemExit("Expected one [Display] in private SkyrimPrefs.ini")
    with dest.open("xb") as f:
        f.write("".join(out).encode("latin1"))
    return source.name
