"""Publish the stock stance inventory and evidence without shipping game assets."""
import argparse
import json
from pathlib import Path

from preview import OUT
from verify import require


def collect(directory):
    models = json.loads((directory/"stance.json").read_bytes())["projects"]
    live = json.loads((directory/"stance-live.json").read_bytes())
    pairs = json.loads((directory/"stance-pairs.json").read_bytes())
    require(len(models) == 49, "Incomplete project inventory")
    for project, model in models.items():
        if not model["clips"]:
            continue
        limbs = len(model["markers"])
        trials = [record[project] for record in live.values() if project in record]
        complete = [t for t in trials if t["direct"]+t["projected"] == limbs and t["poses"]]
        require(complete, f"{project}: missing live markers")
        model["direct"] = complete[0]["direct"]
        model["live"] = [dict(trial=t["trial"], clip=w["clip"], cycles=w["cycles"], world=w["world"],
                              slip=w["cuts"][1]["slip"], correlation=w["minCorrelation"])
                         for t in complete for w in t["checks"]]
        for clip in model["clips"]:
            require(len(clip["phases"]) == limbs, f"{project}: marker mismatch")
        for p in model["proposals"]:
            require(any(c["stable"] and c["binding"] == p["binding"] for c in model["clips"]),
                    f"{project}: unqualified proposal")
            base = f'{project}-{p["state"]}-{p["point"]}'
            p["tests"] = []
            for key in (base, base+"-repeat"):
                if key not in pairs:
                    continue
                pair = pairs[key]
                result = dict(status=pair["status"])
                if pair["stock"]["checks"] and pair["preview"]["checks"]:
                    for mode in ("stock", "preview"):
                        trial = pair[mode]
                        require(all(w["binding"] == p["binding"] and w["state"] == p["state"]
                                    for w in trial["checks"]), f"{key}: A/B identity mismatch")
                        result[mode] = trial["slip"][1]
                p["tests"].append(result)
    return models


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT/"stance.html")
    args = parser.parse_args()
    projects = collect(OUT)
    template = Path(__file__).with_name("stance.html").read_text()
    data = json.dumps(projects, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    args.out.write_text(template.replace("/*MODELS*/", data))
    print(args.out, len(projects), "projects")
