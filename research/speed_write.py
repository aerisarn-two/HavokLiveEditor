"""SpeedData write-back for the Actors launcher. Never run cache I/O on the game thread."""
from contextlib import contextmanager
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import threading

from preview import GAME, REPLAY, SAVE, SAVE_LABEL, SAVE_REQUEST, SAVE_RESULT
from verify import EXE, require

FILE = "speeddatasinglefile.txt"


def existing(directory, name):
    matches = [p for p in directory.iterdir() if p.name.casefold() == name] if directory.exists() else []
    require(len(matches) <= 1, f"Ambiguous case for {name}")
    path = matches[0] if matches else directory / name
    require(not path.is_symlink(), f"Resolve linked path first: {path}")
    return path


def target(data):
    meshes = existing(data, "meshes")
    split = existing(meshes, "speeddata")
    require(not split.exists() or not any(p.suffix.lower() == ".spd" for p in split.rglob("*")),
            "Standalone .spd precedence not verified")
    return existing(meshes, FILE)


def helper(*args, request=None):
    proc = subprocess.run(["dotnet", str(REPLAY), str(EXE.parent / "Data"), *args],
                          input=request, capture_output=True, timeout=15)
    if proc.returncode:
        message = proc.stderr.decode(errors="replace").strip() or f"Replay exited with {proc.returncode}"
        raise RuntimeError(message.splitlines()[0][:125])
    return proc.stdout


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


@contextmanager
def staged(path, blob):
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".hle-speed-", delete=False) as f:
        temp = Path(f.name)
    try:
        temp.write_bytes(blob)
        if path.exists():
            temp.chmod(path.stat().st_mode & 0o777)
        with temp.open("rb") as f:
            os.fsync(f.fileno())
            require(f.read() == blob, "SpeedData write verification failed")
        yield temp
    finally:
        temp.unlink(missing_ok=True)


def rollback(data, journal, *, resolve=target, archive="--speed-bytes"):
    record = json.loads(journal.read_bytes())
    path = resolve(data)
    revision = record["revision"]
    require(str(path) == record["path"] and revision >= 1, "Different cache destination")
    prior = journal.with_name(f"{revision-1}.bin").read_bytes()
    require(digest(prior) == record["before"], "Wrong backup")

    def check():
        require(resolve(data) == path and path.is_file() and digest(path.read_bytes()) == record["after"],
                "Cache has changed since this save")

    if revision == 1 and not record["firstLoose"]:
        require(helper(archive) == prior, "Archive changed")
        check()
        path.unlink()
    else:
        with staged(path, prior) as temp:
            check()
            os.replace(temp, path)


class CacheWriter:
    resolve = staticmethod(target)
    archive = "--speed-bytes"
    label = "SpeedData"

    def __init__(self, data, history):
        self.data = data
        self.path = self.resolve(data)
        self.loose = self.path.exists()
        self.history = history
        history.mkdir(parents=True, exist_ok=False)
        self.revision = 0
        self.source = history / "0.bin"
        self.source.write_bytes(self.path.read_bytes() if self.loose else helper(self.archive))
        self.hash = digest(self.source.read_bytes())
        self.first_loose = self.loose

    def check_source(self):
        require(self.resolve(self.data) == self.path and self.path.exists() == self.loose, "Cache source changed")
        current = self.path.read_bytes() if self.loose else helper(self.archive)
        require(digest(current) == self.hash, f"{self.label} changed externally; reopen the session")

    def commit(self, patch, command):
        revision = self.revision
        prior = self.history / f"{revision}.bin"
        require(digest(prior.read_bytes()) == self.hash, "Changed session snapshot")
        edited = helper(*command, request=json.dumps(patch, allow_nan=False).encode())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        record = dict(path=str(self.path), firstLoose=self.first_loose, before=self.hash, after=digest(edited),
                      revision=revision+1, patch=patch)
        with staged(self.path, edited) as temp:
            self.check_source()
            (self.history / f"{revision+1}.bin").write_bytes(edited)
            journal = self.history / f"{revision+1}.json"
            journal.write_text(json.dumps(record, indent=2))
            try:
                if self.loose:
                    self.check_source()
                    os.replace(temp, self.path)
                else:
                    os.link(temp, self.path)  # Atomic creation; fail if a loose file just appeared.
            except Exception:
                journal.unlink()
                raise
            self.loose = True
            self.revision += 1
            self.hash = record["after"]
        print(f"Saved {self.label} #{self.revision}: {patch}  Rollback journal: {journal}", flush=True)

    def stage(self):
        if self.loose:
            meshes = GAME / "Data/meshes"
            meshes.mkdir(exist_ok=True)
            (meshes / self.path.name.lower()).write_bytes(self.source.read_bytes())

    @contextmanager
    def serve_one(self, session, offset, request):
        """One shared save, with a path and reply immediately following the request."""
        label = str(self.path).encode()
        require(len(label) < 256, f"{self.label} path too long")
        end = offset + request.size
        struct.pack_into("<256s", session, end, label)
        struct.pack_into("<I", session, offset, 1)
        stop = threading.Event()

        def listen():
            while True:
                stopping = stop.wait(.02)
                if session[offset] == 2:
                    try:
                        result = self.save(session[offset:end])
                        status, message = 3, result + ". Restart to load and edit again."
                    except Exception as error:
                        status, message = 4, str(error)
                        print(f"{self.label} save failed: {error}", flush=True)
                    struct.pack_into("<128s", session, end+256, message.encode("ascii", "replace")[:127])
                    struct.pack_into("<I", session, offset, status)
                if stopping:
                    return

        worker = threading.Thread(target=listen, name=self.label)
        worker.start()
        try:
            yield
        finally:
            stop.set()
            worker.join()


class Writer(CacheWriter):
    def save(self, request):
        state, revision, project, key, ordinal, point, heading, old, y, x = SAVE_REQUEST.unpack(request)
        require(state == 2 and revision == self.revision, "Stale edit")
        patch = dict(Project=project.partition(b"\0")[0].decode("ascii"), State=key, Ordinal=ordinal,
                     Heading=heading, Point=point, OldX=old, Y=y, X=x)
        self.commit(patch, ["--cache", str(self.history / f"{revision}.bin"), "--patch-point"])

    @contextmanager
    def serve(self, session):
        label = str(self.path).encode("utf-8")
        require(len(label) < 256, "SpeedData path too long")
        session[SAVE_LABEL:SAVE_LABEL+len(label)] = label
        struct.pack_into("<I", session, SAVE, 1)
        stop = threading.Event()

        def listen():
            while True:
                stopping = stop.wait(.02)
                if session[SAVE] == 2:
                    try:
                        self.save(session[SAVE:SAVE_LABEL])
                        status, message = 3, f"Saved #{self.revision} - shared"
                    except Exception as error:
                        status, message = 4, str(error)
                        print(f"SpeedData save failed: {error}", flush=True)
                    struct.pack_into("<128s", session, SAVE_RESULT, message.encode("ascii", "replace")[:127])
                    struct.pack_into("<I", session, SAVE, status)
                if stopping:
                    return

        worker = threading.Thread(target=listen, name="SpeedData")
        worker.start()
        try:
            yield
        finally:
            stop.set()
            worker.join()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Restore the previous installed SpeedData revision.")
    parser.add_argument("--rollback", type=Path, required=True, metavar="JOURNAL")
    args = parser.parse_args()
    rollback(EXE.parent / "Data", args.rollback)
    print("Restored SpeedData from", args.rollback)
