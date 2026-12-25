# Creature measurements — Skyrim SE 1.7.104.0

**All 49 stock animation set projects ran in-game.** The speed lookup
matched Skyrim exactly. Translation and rotation matched within the limits
below. **Only 38 projects have a speed ladder that HKSK can trace to the
sampler output.** A correct lookup is not enough to predict actor speed.

[Per-project measurements](creature-table.md) · [Player inspector](locomotion-inspector.md) ·
[Stance and slip by project](creature-stance.md) ·
[Actor controls](locomotion-inspector.md#select-an-actor-and-tune-movement) ·
[Probe instructions and addresses](../research/README.md#all-project-engine-checks)

## What was checked

The inventory comes from `animationsetdatasinglefile.txt` in the stock
animation BSA. Its 49 names (990 sets) match both the actor projects with
cached motion and the SpeedData blocks. A project can serve many races and
NPCs. Conversely, the player runs two graphs. This is coverage by project,
not by individual NPC, race, combat action or animation set.

| Test | Result |
|---|---|
| Direct calls into Skyrim's speed database | 41,643/41,643 matched HKSK exactly across 1,634 heading records |
| Direct calls into Skyrim's motion database | 6,725 authored blocks, 10,356 clip lookups, 111,877 paired translation and rotation samples |
| Largest translation error | 0.000244141 game units, on DragonProject |
| Largest quaternion error | 0.000000167 in four-component distance, on DefaultFemale |
| Gameplay | 35,896 queries replayed, maximum error zero. All 41 sampler projects issued positive goals. |
| Graphs without a sampler | All eight updated and played clips. None issued a speed query. |

The direct test supplies synthetic inputs to the game's real lookup routines.
The gameplay test observes actors independently, with stock curves. The
second test caught **926 calls with no matching state**. Skyrim returned the
goal unchanged in every case. Netch alone accounted for 388 calls at state
−1. Other misses: DefaultFemale 12, DraugrSkeleton 3, Falmer 0 and 3,
Skeever 91 and WerewolfBeast 1. Those are state numbers, not counts.

## HorseProject forward trot

[Stock curve](../screenshots/2026-12-24-trot-stock.png) ·
[Edited curve](../screenshots/2026-12-24-trot-preview.png) ·
[Reproduce the check](../research/README.md#moving-horse-verification)

**The edit slowed the animation while the horse kept its pace.** Four runs
used the same temporary forward walk limit of 250.22 units/s to reach the
trot segment. The game supplied the actual goal and heading. The only curve
change was point 12 in state 60, heading 0, at fixed Y 268.222778.

| Mean of two runs | Stock X 275.5 | Preview X 270 |
|---|---:|---:|
| Weight on the faster trot clip | 46.56% | 42.74% |
| Observed clip clock | 0.81655× | 0.80596× |
| Measured horizontal speed | 250.03 | 249.83 |

The inspector's **Playback 1.00×** is the authored rate on `TrotForward`.
**Clip rate** shows the actual local clock shared with `TrotForwardSlow`.
The change reached both clocks. It did not reliably reduce foot sliding.
The estimated speed of low hooves depends on the height used to identify
contact, and the direction of the comparison can reverse with a 0.25-unit
change. Treat 270 as a test edit, not a recommended calibration.

## Which formula applies?

**No sampler does not mean direct MOVT speed.** The controller can still read
directional walk/run limits from the actor's current movement type. A race
override or actor adjustment can change them before the read. An actor using
animation-driven movement can travel differently again. Compare the source,
resolved limits, controller return and measured travel separately.

1. **SpeedData** selects an exact state and the first stored heading at or
   above the request, wrapping to forward. Search the stored Y values for
   the goal and interpolate X from the surrounding points. Keep the original
   order and midpoint equality behavior on repeated values. Missing state,
   empty curve and above-range requests return the goal. The output is a
   blend parameter; it is not measured velocity.
2. **Animation data** resolves a clip within its own project. For a linear
   translation segment use `a × (1 − t) + b × t`, with `t` computed from
   the runtime half-precision key times. Start at the origin. On a curved
   path, subtract positions at the actual clip times; endpoint displacement
   divided by duration is not instantaneous speed. Use the synchronized
   clock once, even when multiple active clips share a movement block.
3. **Rotation** starts at identity. The runtime returns WXYZ; HKSK stores
   XYZW. The engine corrects the interpolation fraction using the quaternion
   dot product and normalizes the linear blend. See
   [`rotation()`](../research/projects.py) for the measured constants.
4. **World speed** here is the sum of horizontal step lengths divided by
   total simulation time on consecutive updates of the same graph. It includes
   idling, combat, collisions and displacement during other actions. The
   raw report also records 3D travel. A graph goal, clip rate or root-motion
   estimate cannot substitute for measured world travel.

### Reading the table

`Blocks` counts authored movement keys. `Sweep` counts direct speed tests.
`Updates`, `Queries` (positive goals in parentheses), elapsed seconds and
horizontal speed are from six QASmoke runs. Player rows use the first run
only; replay includes the repeated player controls. A dash means no query.
**XY u/s is a trial average, not a recommended walk or run setting.**

`Speed input` is the ladder binding in the shipped behavior files. The
sampler output can be `SpeedSampled`, `SampledSpeed` or `HorseSpeedSampled`.
The following projects need special treatment:

- **Netch** blends on `SpeedDamped`; **slaughterfish** blends on raw `Speed`.
  **Dwarven spider centurion** wrote a result on 544 updates, but no
  sampler-fed ladder was identified. Don't assume an edit reaches any of
  these blends.
- **Flame and storm atronachs, chaurus flyer, dragon, dragon priest, ice
  wraith, wisp and witchlight** have no sampler modifier. `none` means
  no sampler, not no motion.
- **`jump`** suppresses five trial averages. An XY step exceeded both 128
  units and 1,500 units/s. This is an outlier screen, not an engine limit.
  The dragon moved about 3,170 units in 3D in one 16 ms interval in an
  interior. Its raw average is unsuitable for flight tuning.

### Why the follow-up cells matter

In the first pass, 35 sampler projects requested positive goals. Six had
only zero goals. We rechecked those six in other conditions:

| Project | Follow-up | Positive / total queries |
|---|---|---:|
| Chicken | Bannered Mare | 100 / 347 |
| Dog | Bannered Mare | 394 / 650 |
| Bear | Bannered Mare | 55 / 325 |
| DefaultMale | Controlled walk, stock phase | 269 / 273 |
| FirstPerson | Same walk | 268 / 272 |
| Slaughterfish | Purewater Run, two stock fish | 523 / 800 |

The fish were stationary in the dry test cell. In water, `000C9AA9` and
`000C9AAA` played swim clips and averaged 18.59 and 18.85 horizontal units/s
across the trial. Their peak goals were near 180. These are different
measurements, not a tenfold formula error.

For tuning, use a steady segment of a specific gait and compare it with a
repeat at the same input. The [player's stance-drift estimator](locomotion-inspector.md)
depends on human foot bones and events. It has not been validated for
quadrupeds, swimming or flight.
