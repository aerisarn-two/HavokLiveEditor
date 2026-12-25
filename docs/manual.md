# Havok Live Editor · Modifying Creatures and Testing Them In-Game

[Italiano](manuale.md) · [Project list](creature-table.md) · [Actor gallery](../screenshots/2026-12-24-actor-controls/README.md)

## Quick start · Standard SKSE installation

Use **Skyrim Special Edition 1.7.104.0** (Steam, Windows x64), [SKSE 2.3.1](https://skse.silverlock.org/),
[Address Library v13](https://www.nexusmods.com/skyrimspecialedition/mods/32444) for that runtime
and the [Visual C++ x64 runtime](https://aka.ms/vs/17/release/vc_redist.x64.exe).
The DLL checks the exact game version.

1. Download **HavokLiveEditor-win64** from a successful [Actions build](https://github.com/aerisarn-two/HavokLiveEditor/actions/workflows/build.yml).
   Install the ZIP as a mod or extract it under `Data`. Check for
   `Data/SKSE/Plugins/HavokLiveEditor.dll` and `versionlib-1-7-104-0.bin` in the same folder.
2. Launch `skse64_loader.exe` through your usual profile. Load a save and stand near the
   actor you want to inspect. Close the menus and press **F10** with the game in focus.
3. Use **↑/↓** to select a reference and **Enter** to inspect it. **P** pins a comparison.
   The same reference can have two graphs. Use the **Ref** and **Project** columns to tell them apart.

![The Actors list with two player graphs in the Bannered Mare](../screenshots/standalone/actors.png)

**One capture per launch.** All actors share 8,192 samples, so crowded cells fill the
buffer quickly. **End**, loading another save or starting a new game stops an active
capture and clears the preview. Restart Skyrim to capture again.

## Preview a movement limit

Wait for **Stock read**. Leave **All** and **Both** selected and press **PgDn** once
to stage 95%. Press **F8**. **Pending read** means the controller has yet to ask
for the new values. At **Preview read**, compare **Actor** with **Returned**.
These are walk/run limits. **World XY** measures actual horizontal travel in units per second.

![Preview read with all limits scaled to 95 percent](../screenshots/standalone/movt.png)

In the **Forward** row the controller received `78.4/335.1` instead of `82.5/352.8`.
The player is idle. After undo, **Returned** matches **Actor** again, even though
the draft still shows 95%.

![Stock read after undo](../screenshots/standalone/undo.png)

Use **←/→** to choose a direction and **G** to cycle Walk, Run and Both.
**PgUp/PgDn** change the scale by 5 percentage points, or 0.1 with **Shift**.
Press **F8** again and wait for **Stock read**. **Home** resets the draft.
**Backspace** returns to the list. Switching actors also cancels the preview.

The standard installation offers the actor list, live readings and a temporary MOVT preview.
It writes no game assets. See the [illustrated installation guide](../README.md) for troubleshooting.

## Laboratory workflow

The numbered sections below require the separate Linux/Wine development workspace,
including the SKSE debug launcher, HKSK and Replay. These tools are outside the plugin ZIP.
The launcher creates a disposable game directory and supplies the data for the additional panels.

**Edit the project and use two actors to measure the result.**
For your first test, preview the change on horse A and keep horse B as a control.
Compare the same movement on both horses. After a shared save, restart
and verify that **both** load the change.

## 1. First test with temporary game files

These commands are for the Linux workspace already set up with Skyrim SE
1.7.104.0, SKSE 2.3.1 Debug, CommonLib and Address Library v13.
Use the graphical desktop and start one session at a time. The program calls
`./debug-skse.sh runtime` in the dedicated Wine prefix. If it finds an existing
`SkyrimCustom.ini` in the profile's Documents folder, it stops.
[Prerequisites and environment](../research/README.md#gameplay-probes).

```bash
cd ~/Dev/skyrim
export DOTNET_ROOT="$HOME/.dotnet"
bash HavokLiveEditor/build.sh
python3 HavokLiveEditor/research/verify.py
python3 HavokLiveEditor/research/actors.py --graph-smoke horse --screenshot
```

The test sets up two horses in cell `QASmoke`, sends the same attack 30 video
frames apart and exits on its own. Look for two results with different actor IDs
and graphs, the same `template`, different `clone` values, `binding: 1` and transitions
**0 → 21 → 0**. The check also verifies receipt of `HitFrame` and
`returnToDefault`. To repeat the analysis without opening Skyrim:

```bash
python3 HavokLiveEditor/research/actors.py --graph-smoke horse --offline
```

Results are in `build/havok-live/graph-horse.{json,log,png}`. Keep a copy
before repeating the same test. `--offline` reads the last capture: to verify
a save you need a **new process**.

## 2. Choose the actor and read the graph

```bash
python3 HavokLiveEditor/research/actors.py --project HorseProject --inspect-graph
```

1. In **Actors** select a row with the mouse or **↑/↓**, then **Enter**.
   Note the actor ID and the graph number `G`. **Backspace** closes the panel,
   **End** terminates the test. The session also ends on its own.
2. Choose **Event → HitFrame → Arm trace** and press **Replay Attack2**.
   In **States** look for `RootBehavior` 21, `Attack1Behavior` 1 and the clip
   `Attack2`. In **Signals** verify the state change: sending the event alone
   does not prove the actor actually attacked.
3. Use **<** and **>** to compare samples before and after the event.
   **Variables** highlights changes, **Source** shows the file and links.
   **Go live** returns to the present. Repeat on the second actor.
4. **Hold trace** freezes the display. To actually advance one step, on the
   first horse with original data press **Hold graph after HitFrame** before
   **Replay Attack2**, then **Step graph** and **Resume**. The world keeps
   moving; the hold expires after 120 video frames.

`T` identifies a shared template and `C` an active clone. If the engine
recreates the graph, select its new row. IDs are local to the current session.
[On-screen example](../screenshots/2026-12-24-graph-horse.png) ·
[Debugger guide](graph-debugger.md).

### Test a private transition on the first horse

Run the command above with stock HKX and AnimationData. Click **Go live** if
the trace is held and wait for `RootBehavior` to reach state 0.
On the first horse press **Preview Attack2 -> Attack1 once**. This sends
the attack automatically. Look for `attackStart_Attack2 #129` together with
**Private Attack1**, nested state 0 and `Attack1` with binding 0. Wait for the
return to state 0 and press **Replay Attack2**: you should see nested state 1
and binding 1 again. Repeat the normal attack on B.

The test uses two transitions already present and lasts a single attack. It does
not save the graph. **Cancel private preview** cancels a pending request without
interrupting an attack already started. **Source** continues to show the
original file. [In-game example](../screenshots/2026-12-24-graph-private.png).

### Open a creature project from a mod

Start with the project HKX, not a behavior filename. This example reads
loose files from the mod's Data directory over the stock animation archive.
Use `--bsa /path/to/Mod.bsa` for additional archives, in load order.

```bash
python3 HavokLiveEditor/research/graph_trace.py --data /path/to/Data \
  --project-hkx "meshes/actors/MyCreature/MyProject.hkx" > /tmp/opencode/my-project.json
```

Check `character`, `rig`, `entry`, `origins`, `references` and `slots`.
For a clip, compare **Source → Character slots** with its live binding.
`none` means the character does not list that path; `missing HKX` means
the resolver could not find the file. The two can occur independently.
This read-only inspection needs no NPC or cache. For a live test with
installed loose HKX and merged AnimationData, choose an NPC base explicitly:

```bash
python3 HavokLiveEditor/research/actors.py --inspect-graph --project MyProject \
  --actor-base 001234:MyMod.esp --graph-plugin MyMod.esp
```

Use the local NPC ID and its defining plugin. List additional **already
active** plugins in load order with repeated `--graph-plugin`. The NPC
must have its own race data, not a template. The launcher checks the
race graph and spawns two copies in QASmoke. Graph replacement and clock
stepping remain separate stock horse experiments.

## 3. Choose what to modify

| Problem | Panel | What to check |
|---|---|---|
| Feet slide at constant speed | Graph / SpeedData | Compare playback rates at the same world speed. |
| Walk or run speed limit needs adjusting | MOVT | Check **Returned** after a new read. Preview only. |
| Attack moves the animal too far | AnimationData | Compare **Predicted**, **World** and **Gap**. |
| Hit lands too early | Event time | Compare the HKX source with **Last received** after restart. |
| AI misjudges range while moving | AnimationSetData | Wait for **AI confirmed**. |
| Pose or clip duration needs adjusting | HKX | Check the revision and **Preview** status. |

### Adjust locomotion

```bash
python3 HavokLiveEditor/research/actors.py --project HorseProject --edit-speeddata
```

1. Select B and press **P** to keep it as reference. Then open A.
   **Insert** toggles between Graph and MOVT. To practice without saving,
   omit `--edit-speeddata`: the reference curve will come from the archive.
2. In Graph follow readings until you recognize gait, state and direction.
   Pick a point on the active segment with **←/→**. The horizontal axis is the
   requested speed **Y**; dragging vertically changes **X**, the animation blend
   input. Try **PgDn** once (−0.5), or **Shift** for fine adjustment.
   **Esc** cancels the drag.
3. Toggle with **F8**. Wait for **HIT**, compare **Sample → Effective** and
   look for **MATCH**. Compare several strides at the same heading and similar
   **World XY** speed. **Pending** means the segment has not been used yet. If the
   sampler is missing, the reference speed is only for comparison.
4. **Undo/Redo** step through your edits. **Home** or **Follow** discards the draft.
   To keep it press **Save to SpeedData**, wait for **Saved #N – shared** and
   copy the rollback journal path. Matching readings on both actors immediately
   use the saved value.

In MOVT choose direction with **←/→**, walk/run with **G** and scale with
**PgUp/PgDn**. Compare **Actor** and **Returned**. An animation-driven movement
may ignore these limits. Switching actors cancels the preview.
[Horse curve](../screenshots/2026-12-24-horse-curve.png) ·
[Details](locomotion-inspector.md).

### Shorten a bear lunge

```bash
python3 HavokLiveEditor/research/actors.py --project BearProject --edit-animationdata
```

On A choose `AttackLeft1`, set **Travel scale** to `0.75`, enable
**Preview actor** and press **Replay attack**. Check **Last travel** for a
new reading. Repeat without preview, then on B with `AttackLeft1[Mirrored]`. The
two clips share movement block 4: the preview affects one clip on one actor,
**Save to AnimationData** affects both. The **World** distance may differ from the prediction due
to rotations, blends and collisions. Changing **Motion duration** redistributes
movement key timings; the clip and events keep their own timings.
[Trajectory](../screenshots/2026-12-24-travel-bear.png).

### Move HitFrame

```bash
python3 HavokLiveEditor/research/actors.py --project HorseProject --edit-animationdata
```

1. Select `Attack2` and press **Replay attack**. Note the local time in
   **Last received**. **Use live** selects the sampled clip once.
2. Choose **Event time → HitFrame**. Check the occurrence, the file and all
   users. In the original `HitFrame` is an annotation in `animations/attack2.hkx`
   at about `0.567` s; `returnToDefault` comes from `behaviors/horsebehavior.hkx`,
   8 ms before the end. **Clone** may include annotations too. The same name on
   multiple rows does not imply multiple hits.
3. Drag the marker or enter an absolute time, for example `0.9` s. Choose
   **one** mode:

   | Button | Effect |
   |---|---|
   | **Save synchronized** (default) | Updates the HKX source and compatible cache entries. |
   | **Save HKX only** | Changes the time in the source; the cache may remain different. |
   | **Save cache time only** | Changes only the cache occurrence. The horse still receives the hit at the HKX time. |

4. Exit, reopen with the same command and repeat the attack on A and B. After
   the synchronized save look for receipt around `0.9` s, within sampling
   tolerance. This is the observed time on the actor, not a damage measurement.
   If the source is ambiguous or shared across projects, the editor blocks the
   HKX write. **Undo** reverts the draft to the cache.
   [Sources and limits](animation-data.md).

### Test an AI-chosen attack

```bash
python3 HavokLiveEditor/research/actors.py --project HorseProject --inspect-sets --combat
python3 HavokLiveEditor/research/actors.py --project HorseProject --edit-sets
```

Close the first session before starting the second. In combat, B is a deer
that serves as the target. The AI decides when to attack. In **Follow race owner**
choose a melee attack that matches the observed hand types and has a positive
`HitFrame` time. Switch between **Preview attacker speed**
and **Preview hit translation**. Wait for a new evaluation and **AI confirmed**;
**Undo preview** requests the original behavior at the next AI check.
**Save shared SetData** applies the choice to all users of the mapping at next launch.
[Interpreting the prediction](animation-sets.md).

### Test a clip modified externally

```bash
python3 HavokLiveEditor/research/actors.py --project HorseProject \
  --reload-hkx Attack2 --export build/havok-live/prova.hkx
python3 HavokLiveEditor/research/actors.py --project HorseProject \
  --reload-hkx Attack2 --watch build/havok-live/prova.hkx
```

Use a new path outside `Data`. Edit the exported copy with an HKX SE editor,
keeping skeleton, track order and bindings. Save it to the same path. Press
**Replay attack**. **Waiting** indicates the actor has not yet used the revision;
**Preview** confirms the read. An invalid revision leaves the last accepted one
active. Toggle **Preview actor**; to move the test select B and press
**Preview on this actor**. **Save shared HKX** writes only the HKX.
**Roll back saved HKX** restores the file. [Compatibility and examples](idle-reload.md).

## 4. Save and roll back

**Save** in the interactive editors writes directly into `Data/meshes`:
`speeddatasinglefile.txt`, `animationdatasinglefile.txt`,
`animationsetdatasinglefile.txt` or the indicated HKX path. If the loose file is
missing, the first save starts from the original archive and creates the file at
the correct path. The BSA remains intact. The game profile must load loose files.
The program sees physical files and the original archive; it does not reconstruct
the virtual load order of a mod manager.

For AnimationData, SetData and HKX perform one save per session. To undo a
write, exit the game and replace `JOURNAL` with the path printed in the terminal.
Run **only** the relevant line:

```bash
python3 HavokLiveEditor/research/speed_write.py --rollback "JOURNAL"
python3 HavokLiveEditor/research/animation_write.py --rollback "JOURNAL"
python3 HavokLiveEditor/research/set_inspector.py --rollback "JOURNAL"
```

The second line also applies to HKX and events (`event.json`). Undo in reverse
order. If it was the first extraction the loose copy is removed; otherwise the
previous version is restored. If the file changed after the save, compare it with
the backup before proceeding. Reopen and repeat the initial test to confirm the
rollback.

## 5. Repeatable tests

Run `python3 HavokLiveEditor/research/actors.py` followed by **one** of the
options below. These tests use temporary data: they verify the tool itself. To
check your own change reopen the corresponding editor.

| Option | What it verifies |
|---|---|
| `--curve-smoke` | Editing, saving and reopening a curve. |
| `--travel-smoke` | Lunge and mirrored movement on the two bears. |
| `--event-smoke` | Annotation and trigger, cache and restart. |
| `--set-edit-smoke` | AI prediction, undo, save and restart. |
| `--reload-smoke pose` | Pose replacement and cold load. |
| `--graph-smoke bear` | Conditions and switching between different behaviors. |
| `--graph-smoke private` | A uses `Attack1` once, then falls back to `Attack2` for an invalid destination. B uses `Attack2` both times. |
| `--graph-smoke lifetime` | Unloading and recreating A's graph while B continues. |
| `--graph-smoke transition` | New `HLE_Attack2` event loaded at startup from a test HKX. |
| `--graph-smoke replace` | The rebuilt manager reuses the original template while B is active. |
| `--graph-smoke stage` | Load and discard an edited copy before activation. A and B each complete two `Attack2` runs on their original graphs. |
| `--graph-smoke swap --screenshot` | Replace A's graph at idle, then restore the original. Only in the middle trial does `IdleChairSitting` start `Attack2` on A. B keeps the same graph. |
| `--graph-smoke sync` | Repeat the swap with `blendFast`. Check the variable reads, actor channels, cache, event IDs and receipt times before, during and after the change. |
| `--graph-smoke course` | After the idle swap, start B 90 draws after A. Compare channel values, selector lag, SpeedData, the next forward blend and actual travel before restoring A. |

To check the swap, open the [example capture](../screenshots/2026-12-24-graph-swap.png).
The project still reads `HorseProject`, but the path in **Graph** ends in
`hle01behavior.hkx`. Look for `IdleChairSitting #132`, transition `0 > 21`
and `Attack2` with binding 1. This horse test event does not edit IDLE
records. Replay your capture with
`python3 HavokLiveEditor/research/actors.py --graph-smoke swap --offline`.
Expect six verified attacks and three distinct generations for A.

Replay `--graph-smoke sync --offline` after the live run. The first
request deliberately uses the wrong type: **INT32 rejected** is expected.
The entry blend should last **0.10 → 0.20 → 0.10 s** on A and **0.10 s**
on B throughout. `HitFrame` should still arrive at 0.566667 s on the clip
clock. This tests the engine links at idle; it does not start a paired
animation. `IdleChairSitting` is an input for this test only: as an
outgoing event it has a chair handler.

For the [creature symbol inventory](graph-debugger.md#engine-links),
run `python3 HavokLiveEditor/research/graph_trace.py` and then
`python3 HavokLiveEditor/research/graph_sync.py`. Check **caseCollisions**
and **variableTypeVariants** in `build/havok-live/graph-symbols.json`
before matching names between files.

To compare results note **project, clip, actors A/B, initial state, original
value, change, measurement on A, measurement on B, measurement after rollback**.
If a reading is missing, repeat from a compatible state: a command sent without
an observable effect is not a successful test.
