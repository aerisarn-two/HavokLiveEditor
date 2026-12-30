"""Linux runtime for a named lab. Enter via the workspace skyrim-session.sh."""
from contextlib import ExitStack
from pathlib import Path
import os
import pwd
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[2]
HOME = Path.home()
TITLE = "Skyrim Special Edition"
GAME = HOME / ".local/share/Steam/steamapps/common" / TITLE
PROFILE = HOME / "Documents/My Games" / TITLE
OUT = ROOT / "build/havok-live"


def host_path(path):
    """Expose the actual directory to a controller outside the mount namespace."""
    root = os.getenv("SKYRIM_SLOT_ROOT")
    return Path(root) / "havok-live" / path.relative_to(OUT) if root else path


def directory(path):
    path.mkdir(parents=True, mode=0o700, exist_ok=True)
    if path.resolve() != path:
        raise RuntimeError(f"Expected a private directory: {path}")
    return path


def launch(name, command):
    if (os.getenv("SKYRIM_RUNTIME_LOCKED") != "1" or os.getenv("SKYRIM_SLOT") or
            not re.fullmatch("[a-z0-9][a-z0-9_-]{0,15}", name) or not command):
        raise SystemExit("Use ./skyrim-session.sh --slot NAME command ...")
    if not (GAME / "SkyrimSE.exe.unpacked.exe").is_file():
        raise SystemExit("Missing SkyrimSE.exe.unpacked.exe")
    if os.path.lexists(OUT / "game"):
        raise SystemExit("Existing workspace sandbox; inspect before starting a slot")
    root = directory(ROOT / "build/slots" / name)
    prefix = directory(root / "skyrim-tools/wineprefix")
    user = pwd.getpwuid(os.getuid()).pw_name
    profile = directory(prefix / "drive_c/users" / user / "Documents/My Games" / TITLE)
    for folder in ("Saves", "SKSE"):
        directory(profile / folder)
    for src in PROFILE.iterdir():
        if src.name.lower() in ("skyrim.ini", "skyrimprefs.ini") and not os.path.lexists(profile / src.name):
            shutil.copyfile(src, profile / src.name)

    output = directory(root / "havok-live")
    if os.path.lexists(output / "game"):
        raise SystemExit(f"Inspect interrupted slot before reuse: {output / 'game'}")
    env = dict(os.environ, SKYRIM_SLOT=name, SKYRIM_SLOT_ROOT=str(root),
               WINEPREFIX=str(prefix),
               XDG_CACHE_HOME=str(directory(root / "cache")), TMPDIR=str(directory(root / "tmp")))
    # Keep the desktop/GPU. A private /proc also scopes existing PID discovery,
    # WineDbg and watchdogs. A bind mount (not overlayfs) preserves the
    # socket inode for controllers connecting from the host.
    args = ["bwrap", "--die-with-parent", "--dev-bind", "/", "/",
            "--unshare-pid", "--proc", "/proc", "--ro-bind", GAME, GAME,
            "--bind", profile, PROFILE, "--bind", output, OUT]
    for path in OUT.iterdir():
        if path.is_dir() and not path.is_symlink() and (
                (path / "HavokLiveEditor.dll").is_file() or (path / "replay/Replay.dll").is_file()):
            args.extend(["--ro-bind", path, path])
    for index in ("projects.json", "projects.bin", "stance.json", "stride-rigs.json", "stride-curves.json"):
        if (OUT / index).is_file() and not os.path.lexists(output / index):
            shutil.copyfile(OUT / index, output / index)
    import slot_view
    with ExitStack() as stack:
        view = slot_view.lease(name, stack)
        env.pop("SKYRIM_VIEW", None)
        print(f"Slot {name}: {output}", file=sys.stderr, flush=True)
        if view:
            number, rect = view
            env["SKYRIM_VIEW"] = " ".join(map(str, rect))
            temp = stack.enter_context(TemporaryDirectory(dir=root / "tmp"))
            prefs = Path(temp) / "SkyrimPrefs.ini"
            filename = slot_view.preferences(profile, prefs, rect)
            for path in (profile, PROFILE):
                args.extend(["--bind", prefs, path / filename])
            print(f"Quadrant {number}: x y width height = {env['SKYRIM_VIEW']}", file=sys.stderr, flush=True)
        args.extend(["--chdir", ROOT, "--", sys.executable, "-B", __file__, "--inside", *command])
        result = subprocess.run(args, env=env, close_fds=True)
    return result.returncode if result.returncode >= 0 else 128 - result.returncode


def inside(command):
    prefix = Path(os.environ["WINEPREFIX"])
    if not (os.statvfs(GAME).f_flag & os.ST_RDONLY) or not OUT.samefile(host_path(OUT)):
        raise SystemExit("Missing isolated game or lab mounts")
    ready = prefix / ".lab-ready"
    if not ready.exists():
        # The local Wine package needs zlib before user32 can load. A failed
        # wineboot can still leave system.reg and .update-timestamp behind.
        lib = HOME / ".local/share/skyrim-tools/usr/lib/x86_64-linux-gnu/wine"
        for arch, folder in (("x86_64", "system32"), ("i386", "syswow64")):
            dest = directory(prefix / "drive_c/windows" / folder)
            shutil.copyfile(lib / (arch + "-windows") / "zlib1.dll", dest / "zlib1.dll")
        subprocess.run(["wine", "wineboot", "--update"], check=True)
        subprocess.run(["wineserver", "-w"], check=True, timeout=60)
        ready.touch()
    user = pwd.getpwuid(os.getuid()).pw_name
    profile = prefix / "drive_c/users" / user / "Documents/My Games" / TITLE
    if profile.resolve() != profile or not profile.samefile(PROFILE):
        raise SystemExit("Wine Documents is not private")
    os.execvp(command[0], command)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("Use ./skyrim-session.sh --slot NAME command ...")
    if sys.argv[1] == "--inside":
        inside(sys.argv[2:])
    else:
        sys.exit(launch(sys.argv[1], sys.argv[2:]))
