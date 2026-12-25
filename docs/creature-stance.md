# Creature contact and sliding — stock Skyrim SE 1.7.104.0

[Inspector controls](locomotion-inspector.md#try-a-stance-fit) ·
[Probe instructions and evidence](../research/README.md#creature-stance-survey)

The detector follows each limb through a forward loop. It estimates when the
foot supports the creature, then measures how fast the foot moves across the
world during those intervals. Lower horizontal speed means less sliding.
A contact is inferred from motion, not confirmed by a physics hit.

## Coverage

The 49-project inventory contains 46 creatures and three human control graphs.
The live probe resolved **118 markers on 35 ground rigs**. The first column
of counts is direct scene nodes + positions projected from a live ancestor
using the skeleton's rest offsets. The second counts forward clips that passed
the whole-rig phase checks / clips examined. The final column counts **model
previews**, not proven fixes. A zero is useful: don't change a curve on the
strength of an unstable or ambiguous fit.

| Ground project | Direct + projected | Stable / tested | X previews |
|---|---:|---:|---:|
| AtronachFrostProject | 0 + 2 | 2 / 2 | 0 |
| BallistaCenturion | 0 + 4 | 0 / 2 | 0 |
| BearProject | 0 + 4 | 1 / 3 | 2 |
| BenthicLurkerProject | 0 + 2 | 3 / 3 | 2 |
| BoarProject | 0 + 4 | 3 / 3 | 0 |
| ChaurusProject | 4 + 0 | 1 / 2 | 0 |
| ChickenProject | 0 + 2 | 1 / 2 | 0 |
| DeerProject | 4 + 0 | 2 / 3 | 0 |
| DogProject | 2 + 2 | 3 / 3 | 4 |
| DragonProject | 0 + 2 | 0 / 1 | 0 |
| DraugrProject | 0 + 2 | 14 / 14 | 3 |
| DraugrSkeletonProject | 0 + 2 | 14 / 14 | 0 |
| DwarvenSpiderCenturionProject | 6 + 0 | 0 / 1 | 0 |
| FalmerProject | 0 + 2 | 4 / 5 | 0 |
| FrostbiteSpiderProject | 0 + 8 | 0 / 2 | 0 |
| GiantProject | 0 + 2 | 3 / 3 | 11 |
| GoatProject | 2 + 2 | 1 / 2 | 0 |
| HagravenProject | 2 + 0 | 4 / 4 | 0 |
| HareProject | 4 + 0 | 1 / 2 | 0 |
| HighlandCowProject | 0 + 4 | 2 / 3 | 4 |
| HorkerProject | 0 + 4 | 0 / 2 | 0 |
| HorseProject | 0 + 4 | 2 / 3 | 0 |
| MammothProject | 4 + 0 | 1 / 2 | 0 |
| MudcrabProject | 6 + 0 | 0 / 2 | 0 |
| RieklingProject | 0 + 2 | 6 / 6 | 0 |
| SabreCatProject | 2 + 2 | 2 / 3 | 2 |
| ScribProject | 0 + 6 | 1 / 2 | 0 |
| SkeeverProject | 0 + 4 | 1 / 3 | 0 |
| Spriggan | 0 + 2 | 3 / 3 | 0 |
| SteamProject | 2 + 0 | 2 / 2 | 4 |
| TrollProject | 0 + 2 | 2 / 2 | 4 |
| VampireBruteProject | 0 + 2 | 2 / 2 | 8 |
| VampireLord | 0 + 2 | 2 / 2 | 0 |
| WerewolfBeastProject | 0 + 2 | 2 / 2 | 0 |
| WolfProject | 2 + 2 | 2 / 3 | 4 |
| **Total** | **40 + 78** | **87 / 113** | **48** |

- The six projects without a stable whole-clip result still have individual
  phase estimates. At the middle threshold the strongest clips yielded 4/4
  limbs for Ballista, 2/2 rear toes for the grounded dragon, 5/6 for the
  Dwarven spider, 8/8 for the frostbite spider, 4/4 for Horker and 5/6
  for Mudcrab. These did not hold across thresholds. Dragon has no sampler;
  the Dwarven spider's consuming ladder is unresolved.
- No planted-foot fit applies to these eleven movement profiles: AtronachFlame,
  AtronachStormProject, ChaurusFlyer, Dragon_Priest, HMDaedra, IceWraithProject,
  NetchProject, SlaughterfishProject, SphereCenturion, WispProject and
  WitchlightProject. They float, fly, swim or roll. Use clip timing and
  displacement for these. Netch reads `SpeedDamped`; Slaughterfish reads `Speed`.
- DefaultFemale, DefaultMale and FirstPerson remain controls. Ground-only
  clips are considered for amphibious and flying actors. For the dragon only
  the rear toe pair is sampled; this says nothing about wing contact.

## Reading the result

Each proposal is for **one** point at its own goal, state and heading zero.
An X change also affects the segments either side of that point. Check nearby
speeds and the actor's real graph before saving. For instance, the horse's
275.5 → 270 experiment changed playback but did not pass the model's
improvement test. A stable trot by itself is not a reason to edit that point.

`build/havok-live/stance.json` contains the exact marker names, starts and
lengths in fractions of a loop, and predicted before/after slip for each point.
`stance-live.json` records window acceptance and per-limb velocities;
`stance-pairs.json` compares measured stock and preview runs at the same pace.
