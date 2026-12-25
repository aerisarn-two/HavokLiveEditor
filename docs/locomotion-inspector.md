# Reading the locomotion inspector

## Select an actor and tune movement

From the workspace root, after the [debug prerequisites](../research/README.md#gameplay-probes):

```bash
export DOTNET_ROOT="$HOME/.dotnet"
bash HavokLiveEditor/build.sh
python3 HavokLiveEditor/research/actors.py --creatures 1
```

Choose a group from 1–6 in the [screenshot index](../screenshots/2026-12-24-actor-controls/README.md).
Omit `--creatures` for the Bannered Mare. Each run opens a disposable, time-limited game.
Click an Actors row or use **↑/↓** and **Enter**. Switch rows to follow a different graph.
**P** pins or replaces the comparison actor. **Backspace** closes the inspector; **End** exits.
Graph tokens and spawned references belong to this session only.

**Insert** switches between Graph and MOVT. Changing actors, closing the inspector or
leaving the editor cancels the active preview. The MOVT preview belongs to the actor
and movement type: both player views share it. A SpeedData preview belongs to one
graph; saving the point changes the project for every matching graph.

| Editor | What to adjust | Controls |
|---|---|---|
| MOVT | Actor's resolved walk/run limits in each direction | **←/→** direction, **G** walk/run/both, **PgUp/PgDn** ±5 percentage points, **Shift** for ±0.1. Click the corresponding buttons to cycle or adjust. |
| Graph with a speed query | One point's X on the selected state/heading curve | Drag vertically or use **←/→** point, **PgUp/PgDn** ±0.5. Hold **Shift** for ±0.1 per pixel or keypress. |
| Graph without a sampler | Comparison clip and reference XY speed | **←/→** clip, **PgUp/PgDn** ±0.5 u/s, **Home** follow the active clip. This reference only changes the comparison. |

**F8** toggles the staged edit; **Home** resets it. For MOVT, start on All/Both or
adjust any of the eight scales independently (25–200%). Zero stays zero. A pair
that would put walk above run stays stock. **MOVT** is the loaded record, **Actor**
is the resolved value before preview, **Scale %** is the edit, and **Returned** is
the last controller read. A pending read means the displayed return predates the
requested change. A different movement type, no named read, or movement driven by
animation can all prevent an edit from changing travel. The preview affects the
caller's copy; it does not save an ESP or rewrite the shared record.

For comparison clips the reference is the sum of horizontal distances from the
origin through the authored translation keys, divided by the full clip duration.
The live clip is the upper rung of the captured forward pair or the first readable
active clip; it may not dominate the pose. World XY accumulates consecutive steps
over at least half a second. A gap or implausible jump invalidates the window.

## Try a stance fit

Build the [stock contact model](../research/README.md#creature-stance-survey)
once, then start `python3 HavokLiveEditor/research/actors.py --project DogProject`.
Open Graph, select state 30, heading 0, and use **←/→** to reach point 4.
Violet circles mark predicted alternatives. Hover **Try stance fit** to see
the source clip, X change and estimated horizontal slip at that point's goal.
Click to preview on the selected graph. **F8** compares, **Undo** restores
the prior X and **Home** clears the draft. A fit never saves automatically.

The **Stance model** line appears when the active forward blend uses one
recognized loop on both rungs. Mint marks predicted support, grey marks
swing. Pairs are L1/R1, L2/R2 and so on, front before rear on quadrupeds.
The model uses stock clips; check it against the actual movement of modified
actors. Curve suggestions are hidden for a different curve set or after a
save in the current session. [Coverage and limits](creature-stance.md).

## Edit and save a creature curve

[HorseProject after saving point 12 — full in-game screenshot](../screenshots/2026-12-24-horse-curve.png)

```bash
export DOTNET_ROOT="$HOME/.dotnet"
python3 HavokLiveEditor/research/actors.py --project HorseProject --edit-speeddata
```

`--project` places two actors from the same stock project in QASmoke. You can
also use `--creatures N` for a mixed group. `--edit-speeddata` reads the
installed merged file, falling back to the stock animation archive. Without
this option the probe uses the stock archive and offers preview only.

1. Pick a horse and press **P**, then select the other horse. The graph
   follows live queries until you select a state, heading or point.
   The horizontal coordinate is desired speed **Y** in units/s. The vertical
   coordinate **X** is the blend input Skyrim looks up for that speed.
2. Hover a point to check its index, loaded X, disk X and draft X.
   Drag up for a higher X, down for lower. Hold **Shift** before pressing
   the mouse for fine control. The editor keeps Y fixed and limits X to
   neighboring values. **Esc** during a drag cancels it. **Undo** and
   **Redo** step through completed changes. Only one unsaved point is
   active at a time; save it before moving to another point or actor.
3. Dragging previews immediately. **F8** switches between the local preview
   and the saved curve. **Follow** or **Home** discards the draft and
   follows live queries again. **Pending** means the current query does
   not use the selected segment. Check **Sample** (game at launch),
   **Effective** (returned) and **MATCH** (observed graph variable).
   The highlighted segment shows which pair the search picked. World XY
   and the clip clock are separate measurements.
4. Click **Save to SpeedData** to replace the selected X at the path shown.
   Wait for **Saved #N – shared**. Matching queries on both actors use
   that revision immediately. Further saves preserve previous edits. Undo
   after saving is a local preview; save again to persist the reversal.

The first archive-only save creates `Data/meshes/speeddatasinglefile.txt`.
Later saves replace the existing file at its actual path. This launcher
supports the stock archive plus a direct loose file, with loose loading
enabled in the temporary profile. Other game profiles must also load loose
files for the edit to take effect on restart. Standalone `.spd` files and
virtual mod-manager load orders are outside this resolver.

To undo a disk save after ending the session, use its **Rollback journal**
path printed by the launcher. Restore in reverse order. A changed destination
or backup stops rollback. Undoing the first archive extraction removes the
loose copy so the game reads the archive again.

```bash
python3 HavokLiveEditor/research/speed_write.py --rollback build/havok-live/speed-history/SESSION/1.json
```

## Archived player example

**The numbers in the screenshot are correct to the precision shown. The edit
is deliberately a poor fit.** The player travels at **47.85 units/s**, but
the walking animation advances at a rate that represents only **33.12 units/s**
of authored travel. The left foot slides along the floor during the part of
the stride when it should be nearly stationary. Its estimated drift is
**13.81 units/s**. Switch back to stock with **F8** to see the difference.

[![Enlarged inspector from the live game](../screenshots/2026-12-23-live-inspector-detail.png)](../screenshots/2026-12-23-live-inspector.png)

[Full 1920 × 1060 game frame](../screenshots/2026-12-23-live-inspector.png) ·
Skyrim SE 1.7.104.0 · SKSE 2.3.1 Debug · `QASmoke` · 2026-12-23

## What to compare

| Question | Read these fields | Interpretation in this frame |
|---|---|---|
| How fast did the controller ask the player to move? | **Request** vs **World** | Both round to 47.85. The actor is moving as requested. |
| Did this edit reach the sampler? | **Sample** → **Effective**, **HIT** | The same query would normally return 76.074. The preview returned 70.173. These are blend inputs, not units/s. |
| Did the active animation respond? | **Weight**, **Time**, **Clip** | The upper walk clip has weight 0.8345. Its clock reads 0.386 s and advances at 0.402 local seconds per simulation second. |
| Is the stride keeping up? | **Key 1100** vs **World**, then **Estimated stance drift** | Authored travel is about 14.73 units/s short. The separately measured left-foot speed is 13.81 units/s. |

`#182` is the update number for this graph. `362 / 8000` is the global query
index and the interactive session cutoff. Other graphs also issue queries.
The preceding update of this graph is **360**, not 361. Query 361 belongs to
`FirstPerson`, which stayed at the stock value. The panel displays a completed
pose, so the latest query can be ahead of the displayed one.

## From input to the graph goal

`Player 00000014` is the player reference. `DefaultMale / 0 / forward` is the
selected third-person project, state and direction record. `Heading 0.000`
means straight forward relative to the actor, independent of compass bearing.
The two zeroes have different meanings: state 0 selects a speed table;
heading 0 selects its forward curve.

1. **NPCDefault 80.1 / 370.0** is the forward walk/run pair in the stock
   `Skyrim.esm` MOVT record `0003580D` (`NPC_Default_MT`, movement name
   `NPCDefault`). The helper reads these from the masters. The separate
   [controller trace](../research/README.md#controlled-player-walk) verified
   the live selection and found no matching race override on this player.
2. **Cached 82.50 / 352.77** is the actor's current forward walk/run pair
   from the high process: `82.502998 / 352.766022`. This includes actor
   adjustments. Do not apply a single multiplier to both walk and run.
3. This trial holds forward input **0.74** with running off. The observed
   response curve maps 0.70 → 0.50 and 0.90 → 0.90, so 0.74 maps to **0.58**.
   The controller output, **Request 47.851742**, matches `82.502998 × 0.58`.
4. The graph asks for **Goal 46.458004**, consistent with `80.1 × 0.58`.
   Request/goal and cached/base walk are both about **1.03** here. These
   ratios were measured; the precise normalization site is still unverified.

Changing the speed curve changes how the graph represents this goal. It does
not rewrite the MOVT or the controller's requested speed.

## Why editing X to 70 returns 70.173

The chart plots **goal speed Y horizontally** and **blend input X vertically**.
Gray is stock, green is the staged curve, and the amber ring is the effective
query result. Point numbers start at zero. The chart zooms in on three points:

| Point | Speed Y (units/s) | Stock X | Preview X |
|---:|---:|---:|---:|
| 2 | 29.253757 | 67.5 | 67.5 |
| **3** | **46.124275** | **76.0** | **70.0** |
| 4 | 66.397340 | 80.5 | 80.5 |

The runtime looks up **Y → X**. The goal is slightly above point 3, about
1.65% of the way to point 4. Using the displayed decimals for illustration:

```text
fraction  = (46.458004 - 46.124275) / (66.397340 - 46.124275) ≈ 0.016462
stock     = 76 + fraction × (80.5 - 76) ≈ 76.074
preview   = 70 + fraction × (80.5 - 70) ≈ 70.173
```

The recorded single-precision results were `76.07408142` and `70.17285156`.
`HIT` means the overlay actually changed the returned value. A staged edit
can be active but leave the current query unchanged outside this segment.

## How the blend, clock and speeds were checked

The active `MT_ForwardBlend` has two synchronized children, `MT_WalkForwardSlow`
and `MT_WalkForward`. The following calculations use global queries 360 → 362,
graph 15, updates 181 → 182. The simulation interval was **0.0168333333 s**.

| Panel value | Independent check |
|---|---|
| **Weight 0.8345** | The live child knots are 8.24540043 and 82.45410156. `(70.17285156 − 8.24540043) / (82.45410156 − 8.24540043) ≈ 0.834504`. The generated upper weight was `0.83450389`. |
| **Time 0.386** | The upper clip's local clock reads `0.386254728 s`. This is a time within the clip, not a fraction of a cycle. |
| **Clip 0.402×** | `(0.386254728 − 0.379492968) / 0.0168333333 ≈ 0.401689`. This measures clock advance, not blend weight. For a forward loop, add one duration to a wrapped difference. |
| **Key 1100: 33.12 u/s** | The `DefaultMale` animation-data block travels 93.448 units in 1.13333 s on one linear segment. `0.401689 × 93.448 / 1.13333 ≈ 33.121`. This estimates travel at the observed clip rate. |
| **World 47.85** | Horizontal actor displacement was `0.805522019` units. Dividing by the same timestep gives `47.852793` units/s. This uses actual positions, independently of Request. |

The two clips share animation-data key 1100. Resolve the key by project and
clip name. The runtime binding number happens to match here. Count the travel
once, and do not multiply the synchronized clock by playback speed again.
Other projects or multi-key movements require their own data and interpolation.
See the [all-project measurements](creature-measurements.md) for graph-specific
speed inputs and the in-game tests of the translation and rotation formulas.

Immediately after an edit, the values can briefly disagree. In this recording
query 254 changed the sampler, 256 changed the generated weight, and 258
showed the slower clock. Undo propagated at 844, 846 and 848. Wait for the
new stride before judging the result.

## What “FootLeft · Estimated stance drift 13.81 u/s” means

The player emitted `FootLeft` at query **308**. The inspector follows that
foot's world-space node, ignores the landing transient, and takes the median
horizontal foot speed over intervals wholly inside **150–450 ms** after the
event. It rejects a window if the foot is too high, the walk blend is absent,
or the edit changes. For this frame:

- The 17 accepted intervals ended at queries **328, 330, …, 360**. The left
  foot stayed within **6.253 units** above actor Z at those endpoints; the
  cutoff was 8.
- For each interval, speed is `hypot(ΔfootX, ΔfootY) / ΔsimulationTime`.
  The median was **13.812406 units/s**. Query 362 completed the time window.
- This is a speed magnitude, not distance per step or direction of sliding.
  The `47.85 − 33.12` gap is a whole-stride estimate; foot motion also
  depends on the pose, the part of the stride and IK.

The event marks a footfall, not an exact physical contact interval. Both
Havok ray-hit flags stayed set and neither planted flag distinguished stance
in these walks. The estimate uses the event and foot motion instead.

## Does undo help?

Yes. Two separate walks at about 60 graph updates/s used the same edit,
**X 76 → 70 → stock**, on level ground. Each phase lasted about 4.5 simulation
seconds. The table gives steady-window clock and world speeds, and the median
of complete per-footfall drift estimates. The screenshot shows one footfall,
so its value differs slightly from the phase median.

| Input | Phase | Clip rate | World (u/s) | Stance drift (u/s) |
|---:|---|---:|---:|---:|
| 0.74 | Stock | 0.564× | 47.85 | 1.17 |
| 0.74 | Preview | 0.402× | 47.85 | 13.73 |
| 0.74 | Undo | 0.564× | 47.85 | 1.18 |
| 0.71 | Stock | 0.486× | 42.90 | 1.89 |
| 0.71 | Preview | 0.386× | 42.90 | 10.17 |
| 0.71 | Undo | 0.486× | 42.90 | 1.94 |

**Tuning advice:** compare several left and right steps at the same request,
heading and terrain. Here, move X back toward 76. Prefer lower repeatable
stance drift with stable world speed over forcing two displayed speeds to
match exactly. The best setting for a replacement animation may differ.

## Try it and verify the readings

From the workspace root with the [debug prerequisites](../research/README.md#gameplay-probes):

```bash
export DOTNET_ROOT="$HOME/.dotnet"
bash HavokLiveEditor/build.sh
python3 HavokLiveEditor/research/inspector.py
```

Focus the game window and open **Player / DefaultMale**. Hold **F6** (0.71) or **F7** (0.74) to walk.
**Page Up/Down** changes point 3 X by 0.5; **F8** toggles the staged preview;
**Home** restores X 76 and turns preview off; **End** exits the disposable
session. The initial staged X is 70. The session stops at 8,000 queries or
90 simulation seconds, whichever comes first. This controlled trial targets
the player's third-person forward curve. Use `actors.py` for the general point editor.

```bash
# Separate automated sessions; run one at a time.
python3 HavokLiveEditor/research/inspector.py --smoke
python3 HavokLiveEditor/research/contact.py --input 0.74
python3 HavokLiveEditor/research/contact.py --input 0.71
```

The archived run's `inspector-smoke-20261223.jsonl` holds queries and graph frames;
`inspector-smoke-20261223.json` holds controller readings, poses and events.
These are local copies under `build/havok-live/`. Reruns write `inspector-smoke.*`.
Sequence numbers vary between runs. HKSK reproduced all **1,086** screenshot
run queries and **3,268** controlled-walk queries with zero maximum sampler
error. The clock, position and drift calculations above were checked separately.
See the [runtime evidence](../research/README.md#free-running-walk-and-inspector)
for address checks, limitations and the screenshot command.
