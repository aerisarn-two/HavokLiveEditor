"""Host side of a private native/tuning_profile.h exercise."""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile


def export(replay, source, profile, target, mode):
    receipt = json.loads(subprocess.check_output(
        ["dotnet", replay, ".", "--tune-graph", source, profile, target, mode]))
    if (receipt["preview"] != (mode == "preview") or
            receipt["sha256"] != hashlib.sha256(Path(target).read_bytes()).hexdigest()):
        raise ValueError("Mismatched graph receipt")
    return receipt


def _real(value):
    """Compare the same binary32 values as LiveInputs, including at a bound."""
    return struct.unpack("f", struct.pack("f", value))[0]


def prepare(replay, source, profile, trace, game):
    receipt = export(replay, source, profile, trace/"preview.hkx", "preview")
    inputs = receipt["inputs"]
    with (game/"hle-tuning.txt").open("x") as stream:
        print(len(inputs), file=stream)
        for item in inputs:
            print(*(item[k] for k in ("name", "initial", "low", "high", "step")), file=stream)
    with (trace/"preview.json").open("x") as stream:
        json.dump(receipt, stream, indent=2)
    return receipt


def targets(receipt, current, edits):
    """Named edits produce one complete target; never modify a sibling by index."""
    knobs = receipt["inputs"]
    if not receipt["preview"] or len(current) != len(knobs) or not edits:
        raise ValueError("Missing preview, readback or edit")
    result = dict(zip((k["name"] for k in knobs), current))
    seen = set()
    for edit in edits:
        name, raw = edit.split("=", 1)
        if name not in result or name in seen:
            raise ValueError("Unknown or duplicate input: "+name)
        seen.add(name)
        result[name] = float(raw)
    for k in knobs:
        if not _real(k["low"]) <= _real(result[k["name"]]) <= _real(k["high"]):
            raise ValueError("Out of range: "+k["name"])
    return "tune "+" ".join(map(str, result.values()))


def enqueue(game, prefix, serial, command):
    """One writer wins each serial. Only a later draw acknowledges delivery."""
    if serial < 1 or Path(prefix).name != prefix or "\n" in command:
        raise ValueError("Invalid live command")
    with tempfile.NamedTemporaryFile(dir=game, mode="w") as stream:
        print(command, file=stream, flush=True)
        os.link(stream.name, game/f"{prefix}-{serial}.txt")


def snapshot(receipt, rows, path):
    """Pass [A0,B0,A1,B1,...] readbacks for a fixed, measured interval."""
    knobs = receipt["inputs"]
    if not receipt["preview"] or len(rows) < 2:
        raise ValueError("Expected fixed preview observations")
    values = list(rows[0])
    if len(values) != 2*len(knobs) or any(list(r) != values for r in rows):
        raise ValueError("Inputs not held")
    result = []
    for k, a, b in zip(knobs, values[::2], values[1::2]):
        if _real(b) != _real(k["initial"]) or not _real(k["low"]) <= _real(a) <= _real(k["high"]):
            raise ValueError("Unexpected control or input: "+k["name"])
        result.append(dict(k, value=float(a)))
    with path.open("x") as stream:
        json.dump(dict(sourceSha256=receipt["sourceSha256"], inputs=result), stream, indent=2)


def contacts(draws, tips, height, root, rotation, load=.75):
    """Measure an uninterrupted fixed revision in world and root space.

    rotation maps local column vectors into world space. Missing readings
    invalidate a comparison rather than silently deleting a difficult step.
    """
    import numpy as np
    n = len(draws)
    if (n < 2 or draws.shape != (n,) or not (np.diff(draws) == 1).all() or tips.ndim != 3 or
            tips.shape != (*height.shape, 3) or height.shape[0] != n or not height.shape[1] or
            root.shape != (n, 3) or rotation.shape != (n, 3, 3) or
            not all(np.isfinite(x).all() for x in (tips, height, root, rotation))):
        raise ValueError("Incomplete contact interval")
    local = (tips-root[:, None, :]) @ rotation
    loaded = (height[1:] < load) & (height[:-1] < load)
    slide = np.linalg.norm(np.diff(tips[:, :, :2], axis=0), axis=2)
    step = np.linalg.norm(np.diff(local, axis=0), axis=2)
    root_step = np.linalg.norm(np.diff(root, axis=0), axis=1)
    low = height.min(1)
    i, foot = np.unravel_index(np.where(loaded, slide, -1).argmax(), loaded.shape)
    return dict(first=int(draws[0]), end=int(draws[-1])+1, unsupported=int((low >= load).sum()),
                low=float(low.min()), high=float(low.max()), loaded=int(loaded.sum()),
                slip=float(slide[i, foot]) if loaded.any() else None,
                worst=[int(draws[i]), int(foot)] if loaded.any() else None,
                localStep=float(step.max()), rootStep=float(root_step.max()))
