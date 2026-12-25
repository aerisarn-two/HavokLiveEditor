"""Verify the six HLE7 MOVT captures and assemble a self-contained controls gallery."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

from PIL import Image

from actors import verify_limits
from preview import OUT
from projects import PLAN
from verify import require


def check_frame(name, frame, reads, image):
    with Image.open(image) as screenshot:
        require(screenshot.size == (1920, 1060), f"Unexpected size: {image}")
        screenshot.verify()
    actor = frame["actor"]
    own = [r for r in reads if r["actor"] == actor and r["movt"] == frame["movt"]]
    changed = [r for r in own if r["draw"] == frame["draw"] and r["returned"] != r["stock"]]
    grouped = sum(r["scale"] == [750]*8 and r["stock"] != r["returned"] for r in own)
    isolated = sum(r["scale"] == [1000]*4 + [749] + [1000]*3 and r["stock"] != r["returned"] for r in own)
    result = dict(frame, grouped=grouped, isolated=isolated, sha256=hashlib.sha256(image.read_bytes()).hexdigest())
    if frame["score"] < 3:
        return dict(result, status="Pending" if own else "No named read")
    require(changed, f"{name}: no matching controller sample")
    hit = changed[-1]
    if frame["score"] == 4:
        require(hit["scale"] == [1000]*4 + [749] + [1000]*3 and
                [i for i in range(8) if hit["stock"][i] != hit["returned"][i]] == [4],
                f"{name}: expected an isolated forward walk change")
    else:
        require(hit["scale"] == [750]*8, f"{name}: expected the grouped preview")
    undo = next((r for r in own if r["draw"] > frame["draw"] and not any(r["scale"])
                 and r["stock"] == r["returned"]), None)
    status = "Verified" if grouped and isolated else "Partial"
    return dict(result, stock=hit["stock"], returned=hit["returned"], undo=undo and undo["draw"],
                status=status if undo else "No undo read")


def collect(plan):
    expected = {p["name"]: bool(p["output"]) for p in plan["projects"]}
    results = {}
    counts = dict(reads=0, controls=0, queries=0)
    for batch in range(1, 7):
        trial = OUT / f"actors-{batch}-movt-gallery"
        data = json.loads(trial.with_suffix(".json").read_bytes())
        counts["controls"] += verify_limits(data, True)
        counts["reads"] += len(data["limits"])
        rows = data["graphOnly"] + [json.loads(line) for line in trial.with_suffix(".jsonl").read_text().splitlines()]
        counts["queries"] += len(rows) - len(data["graphOnly"])
        by_slot = {r["seq"]: r for r in rows}
        for name, frame in data["gallery"].items():
            row = by_slot[frame["slot"]]
            require(row["project"] == name and row["form"] == frame["actor"]
                    and row["frame"]["graph"] == frame["graph"], f"{name}: different selected graph")
            if frame["actor"] != "00000014":
                require(data["roster"][frame["actor"]]["project"] == name, f"{name}: wrong placement")
            elif name in results:
                continue
            image = trial / f"{name}.png"
            record = check_frame(name, frame, data["limits"], image)
            results[name] = dict(record, project=name, sampler=expected[name], batch=batch)
    require(results.keys() == expected.keys(), f"Missing: {expected.keys()-results.keys()}")
    require(len({r["sha256"] for r in results.values()}) == len(results), "Duplicate screenshot")
    return sorted(results.values(), key=lambda r: r["project"].lower()), counts


def publish(directory, rows, counts):
    directory.mkdir(parents=True, exist_ok=False)
    for row in rows:
        image = f'{row["project"]}.png'
        shutil.copyfile(OUT / f'actors-{row["batch"]}-movt-gallery' / image, directory / image)
    (directory / "manifest.json").write_text(json.dumps(dict(counts=counts, projects=rows), indent=2) + "\n")
    template = Path(__file__).with_name("gallery.html").read_text()
    (directory / "index.html").write_text(template.replace("/*PROJECTS*/", json.dumps(rows)))
    lines = ["# Actor controls — Skyrim SE 1.7.104.0", "",
             "Open [the gallery](index.html) locally or select a project for its full 1920 × 1060 frame.",
             "Each frame shows the selected graph and the actor's MOVT panel. The two player views share one controller.",
             "Verified means grouped and isolated changes plus a stock read after the pictured edit for that actor and MOVT.",
             "Forward walk values are limits in units/s, not measured travel. [Trace index](manifest.json).", "",
             "| Project | Batch | Sampler | MOVT | Forward walk: stock → returned | Check |",
             "|---|---:|---|---|---:|---|"]
    for r in rows:
        project = r["project"]
        speed = f'{r["stock"][4]:.3f} → {r["returned"][4]:.3f}' if "returned" in r else "—"
        lines.append(f'| [{project}]({project}.png) | {r["batch"]} | {"Yes" if r["sampler"] else "No"} | '
                     f'`{r["movt"]}` | {speed} | {r["status"]} |')
    (directory / "README.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="new gallery directory; omit for verification only")
    args = parser.parse_args()
    rows, counts = collect(json.loads(PLAN.read_bytes()))
    print(len(rows), "distinct frames;", counts)
    print("Exceptions:", [(r["project"], r["status"], r["score"]) for r in rows if r["score"] != 4 or
                          r["status"] != "Verified"])
    if args.out:
        publish(args.out, rows, counts)
