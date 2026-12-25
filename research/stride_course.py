"""Stock ground-locomotion markers and live QASmoke course, one process at a time."""
import argparse
import json

from actors import capture, replay_capture
from preview import OUT
from verify import require


# Indices into the pinned BSA skeleton only, never indices into live boneNodes.
# Pair order L/R; quadrupeds front then rear. Each proxy is tracked separately.
FEET = {
    "HorseProject": [36, 35, 37, 38], "HighlandCowProject": [35, 34, 37, 36],
    "DeerProject": [32, 33, 30, 31], "GoatProject": [22, 24, 25, 26],
    "ChickenProject": [19, 27], "HareProject": [24, 25, 28, 29],
    "DogProject": [27, 28, 29, 30], "WolfProject": [27, 28, 29, 30],
    "BearProject": [25, 30, 15, 20], "SabreCatProject": [46, 55, 39, 40],
    "BoarProject": [49, 59, 6, 10], "SkeeverProject": [41, 42, 31, 32],
    "HorkerProject": [32, 33, 35, 34], "MudcrabProject": [34, 35, 36, 37, 38, 39],
    "ChaurusProject": [33, 34, 35, 36], "ScribProject": [42, 43, 40, 41, 38, 39],
    "FrostbiteSpiderProject": list(range(63, 71)), "DwarvenSpiderCenturionProject": [5, 32, 9, 36, 28, 40],
    "BallistaCenturion": [10, 20, 5, 15], "SteamProject": [11, 12],
    "AtronachFrostProject": [8, 11], "DraugrProject": [22, 23], "DraugrSkeletonProject": [22, 23],
    "FalmerProject": [47, 48], "RieklingProject": [22, 23], "HagravenProject": [11, 16],
    "Spriggan": [50, 51], "TrollProject": [22, 23], "WerewolfBeastProject": [9, 13],
    "VampireLord": [28, 29], "VampireBruteProject": [26, 27], "BenthicLurkerProject": [30, 29],
    "GiantProject": [30, 29], "MammothProject": [17, 16, 19, 18], "DragonProject": [8, 17],
}
OTHER = {
    "FirstPerson": "player view", "DefaultFemale": "human control", "DefaultMale": "human control",
    "HMDaedra": "floating tentacles", "SphereCenturion": "rolling sphere",
    "NetchProject": "hover / SpeedDamped", "SlaughterfishProject": "swim / Speed",
    "AtronachFlame": "hover", "AtronachStormProject": "floating rocks", "ChaurusFlyer": "flight",
    "Dragon_Priest": "hover", "IceWraithProject": "flight", "WispProject": "hover", "WitchlightProject": "flight",
}


def markers(rigs, project):
    bones = rigs[project]["bones"]
    result = []
    for index in FEET[project]:
        bone = bones[index]
        require(0 < bone["parent"] < index and bone["name"], "Unexpected skeletal hierarchy")
        parent = bones[bone["parent"]]
        offset = bone["offset"]
        if project == "BearProject" and index in (15, 20):
            # Both toe and ball slots are absent from the live node map.
            # Transform the toe offset into the ankle's coordinate system.
            import numpy as np
            v = np.array(offset) * parent["scale"]
            q = np.array(parent["rotation"])
            v = v + 2*np.cross(q[:3], np.cross(q[:3], v)+q[3]*v)
            offset = (v + parent["offset"]).tolist()
            parent = bones[parent["parent"]]
        result.append((bone["name"], parent["name"], offset))
    return result


def course(batch, projects, rigs, fit=None, preview=False, pace=0, *, saved=None):
    name = f"stride-{batch}"
    args = argparse.Namespace(project=projects[0], creatures=None, curve_smoke=False, gallery=False,
                              stock=True, stop_path=False, screenshot=preview, smoke=False,
                              movt_smoke=False, fraction=.6, limit=1000, fit=fit, preview=preview, pace=pace)
    target = projects[0] if fit or pace else next(p for p in ("ChickenProject", "HareProject", "HighlandCowProject")
                                                 if p not in projects)
    print(name, projects, flush=True)
    capture(args, name, writer=saved, cold=saved is not None, gait=target,
            rigs={p: markers(rigs, p) for p in projects})
    replay_capture(name)
    if fit:
        rows = list(map(json.loads, (OUT/(name+".jsonl")).read_text().splitlines()))
        changed = [r for r in rows if r["sampled"] != r["effective"]]
        roster = json.loads((OUT/(name+".json")).read_bytes())["roster"]
        require(bool(changed) == preview and all(r["form"] == next(iter(roster)) and
                r["actorEdit"]["point"] == fit["point"] and r["state"] == fit["state"] and
                abs(r["actorEdit"]["x"]-fit["x"]) < .0001 for r in changed), "Fit preview missed or leaked")


def walk_paces(rigs, inventory):
    """Aim inside the slow/normal pair of a stable single-binding walk."""
    for project in FEET:
        for ladder in rigs[project]["ladders"] or []:
            name = ladder["Name"].lower()
            if not ladder["Synchronised"] or "forward" not in name or len(ladder["steps"]) < 2:
                continue
            if any(tag in name for tag in ("left", "right", "swim", "levitate", "run")):
                continue
            a, b = ladder["steps"][:2]
            if a["Animation"] != b["Animation"] or a["Weight"] >= b["Weight"]:
                continue
            if any(c["name"] == a["Animation"] and c["stable"] for c in inventory[project]["clips"]):
                yield project, b["Weight"]*.8
                break


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", type=int, choices=range(1, 13), nargs="+")
    parser.add_argument("--single", choices=FEET)
    parser.add_argument("--repeat", action="store_true", help="keep a second A/B pair")
    parser.add_argument("--walks", action="store_true", help="isolated walk trials for stable slow/normal pairs")
    parser.add_argument("--pair", nargs=2, type=int, metavar=("STATE", "POINT"))
    parser.add_argument("--saved", action="store_true", help="repeat a recorded pair after a disposable shared save")
    args = parser.parse_args()
    rigs = json.loads((OUT/"stride-rigs.json").read_bytes())
    require(set(rigs) == FEET.keys() | OTHER.keys(), "Unknown project inventory")
    if args.saved:
        require(args.single and args.pair and not args.walks,"--saved requires --single PROJECT --pair STATE POINT")
        from calibration import saved_course
        saved_course(args.single,*args.pair,rigs,repeat=args.repeat)
    elif args.walks:
        inventory = json.loads((OUT/"stance.json").read_bytes())["projects"]
        for project, pace in walk_paces(rigs, inventory):
            if not args.single or project == args.single:
                course("walk-"+project, [project], rigs, pace=pace)
    elif args.pair:
        require(args.single, "--pair requires --single PROJECT")
        info = json.loads((OUT/"stance.json").read_bytes())["projects"][args.single]
        fit, = [p for p in info["proposals"] if [p["state"], p["point"]] == args.pair]
        for preview in (False, True):
            batch = f"{args.single}-{fit['state']}-{fit['point']}-" + ("preview" if preview else "stock")
            if args.repeat:
                batch += "-repeat"
            course(batch, [args.single], rigs, fit, preview)
    elif args.single:
        course(args.single, [args.single], rigs)
    else:
        for batch in args.batch or range(1, (len(FEET)+2)//3+1):
            course(batch, list(FEET)[3*batch-3:3*batch], rigs)
