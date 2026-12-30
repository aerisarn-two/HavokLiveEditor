# Havok Live Editor

**Creature editing guide · 0.2.0**\
Skyrim Special Edition 1.7.104.0 · Steam · Windows x64

If a horse slides, compare its leg motion with its ground speed. Change one value, then watch the same gait again before saving.

![Creature tools for a selected horse](../screenshots/creature-guide/picker.png)

### Choose the tool for the job

| What you see | Open | What changes |
|---|---|---|
| A creature walks or runs too fast | F10 · MOVT | One actor’s movement limits, temporarily |
| Feet slide at a particular speed | SpeedData | The animation blend at a requested speed |
| An attack carries the creature too far | AnimationData | Travel stored for that motion |
| The hit arrives early or late | AnimationData → Event time | The event source, its cached time, or both |
| A sound starts too early or late | AnimationData → Event time | The sound cue’s timing (section 5A) |
| The AI judges attack distance poorly | Attack sets | The prediction used for one attack mapping |
| The pose or clip itself needs replacing | Live HKX | A working animation, previewed on one actor |

> **Preview first.** A preview changes the selected actor or graph. A save changes a file used by other creatures too. Loading an older game save does not restore animation files.

### Your first session

Press **F10**, select a walking horse and press **Enter** for movement limits. **F6** opens the other tools for that creature’s project.

## 1 · Install and open the editor

Check `SkyrimSE.exe` under **Properties → Details**. The supported file version is **1.7.104.0**. Other versions, including 1.6.1170 and VR, cannot load this build.

### Set up SKSE

1. Install [SKSE64 2.3.1](https://skse.silverlock.org/), the [Visual C++ x64 Redistributable](https://aka.ms/vs/17/release/vc_redist.x64.exe) and [Address Library v13](https://www.nexusmods.com/skyrimspecialedition/mods/32444) for this game version.
2. From [Releases](https://github.com/aerisarn-two/HavokLiveEditor/releases), download **HavokLiveEditor-win64.zip**. Choose the plugin ZIP rather than the source archive.
3. **MO2:** install the archive and tick the mod in the active profile. **Vortex:** install, enable and deploy. **Manual:** extract directly into the game’s `Data` folder.
4. Check the files visible to the game. Both of these belong under the same `Plugins` folder:

```
Data\SKSE\Plugins\HavokLiveEditor.dll
Data\SKSE\Plugins\versionlib-1-7-104-0.bin
```

5. Launch **SKSE** from the mod manager, or run `skse64_loader.exe` for a manual installation. Load a save and close the menus. The plugin runs entirely inside Skyrim.

### Pick an actor, then a tool

![Actors list with two horses using the same project but different reference IDs](../screenshots/creature-guide/actors.png)

- **F10** opens **Actors**. Select the creature with **↑/↓**. Press **Enter** for movement limits or **F6** for **Creature tools**.
- Choose a tool with **←/→** and, for Live HKX, a clip with **PgUp/PgDn**. Click **Start editing** or press **Enter**. HLE follows the selected creature and shows others using the same project.
- **F6** changes tools. **F10** returns to all actors. **End** closes the editor. Reopen it with **F10**. Switching tools or leaving the editor clears local previews and unsaved drafts.

> The editor periodically clears old measurements while keeping your draft and preview. Loading another save closes the editor. Press **F10** to reopen it. Restart Skyrim to check saved files that the game has already cached.

## 2 · Set a horse’s walking speed

Use **F10** for a reversible test. Find a horse on level ground with room to walk. Stand close enough for its animation to update.

1. Select the horse with **↑/↓** and **Enter**, or click its row. Check the actor ID and `HorseProject`. Identical names can belong to different references.
2. For a comparison, open a second horse and press **P** to pin it. Return to the first horse. Use the same gait and direction on both.
3. Select **Forward** with **←/→** and **Walk** with **G**. Press **PgDn** once to stage 95%. Press **F8**, then wait for **Preview read**.
4. Watch **World XY** while the horse walks. Press **F8** again to compare with the original and **Home** to reset the draft.

![HorseDefault: forward walk changed from 125.1 to 93.7 while run stays 450](../screenshots/creature-guide/horse.png)

The example shows a larger edit. At **74.9%**, the controller received **93.7** instead of **125.1** units per second for forward walking. Forward running stayed at **450**.

### Read the result

| Column | Meaning |
|---|---|
| MOVT | Value in the loaded movement type |
| Actor | Limit resolved for this actor before your edit |
| Scale % | Requested percentage, separately for walk and run |
| Returned | Most recent value read by the movement controller |

**PgUp/PgDn** changes five percentage points. Hold **Shift** for 0.1. Zero stays zero, and an edit that would put walk above run is ignored. **Pending read** means the controller has yet to ask for the new value.

> A limit is a ceiling. A stationary horse can return a new limit while **World XY** stays at zero. MOVT has no file save. Switching actors, closing with **Backspace** or ending capture clears the movement preview.

## 3 · Match a gait to ground speed

Select a horse moving steadily and choose **F6 → SpeedData**. The aim is to make the hoof stay planted during the contact part of a stride.

![Horse speed curve: goal 277.07, point 12 selected, graph value confirmed](../screenshots/creature-guide/speed.png)

### Adjust one point

1. Use **Follow** to see the current **State** and **Heading**. Heading `0` means forward relative to the horse, even if its path crosses the room diagonally. For the illustrated trot, select state `60`, heading `0` and point `12`.
2. The horizontal axis is **Y**, the requested speed in units per second. The vertical axis is **X**, the blend value returned to the graph. Use **←/→** to choose a point and **PgUp/PgDn** to change X by 0.5. Hold **Shift** for 0.1.
3. Press **F8** to compare, or drag the point vertically for immediate preview. **Undo** and **Redo** step through draft changes. **Home** resets the draft. **Insert** switches between the graph and MOVT.
4. Check **Goal**, **Sample** and **Effective** together. In the example the same goal, 277.07, gives 282.976 before and 278.686 after. **MATCH** means the graph stored the effective value. Watch the feet and compare **Clip rate** at similar **World XY**.

If the actor is idle or using another segment, the edit may be pending. **No speed query** means this update cannot demonstrate a curve change.

> **Save to SpeedData** writes one point. Matching graphs can use it on their next query. Save before moving to another point if you want to keep the change. Check it again after restarting.

## 4 · Shorten an attack’s lunge

Select a horse, choose **F6 → AnimationData** and select `Attack2` in the clip list. **Use live** follows the current clip, which may be an idle instead.

![Attack2 with Travel scale at 0.75 and Preview actor enabled](../screenshots/creature-guide/motion.png)

1. Check **Key** and **users**. Several clips, including mirrored attacks, can share a motion. The pale line shows the original forward motion; the colored line shows your draft.
2. Select **Travel scale**, set **0.75** and tick **Preview actor**. Use **Replay attack** when offered, or wait for the creature to perform it. The game can decline a replay request.
3. Check **Last agent read** for the selected attack and scale. Untick the preview and repeat from a similar position. **Undo** resets the value.

![Bear AttackLeft1: predicted 74.73 units, observed 73.01, gap 1.72](../screenshots/creature-guide/travel.png)

This bear’s **Last travel** compares the predicted path with actual travel. The ring marks the start. Turns, collisions and blends can create a gap. A 0.75 scale multiplies stored translations; actual distance need not fall by exactly 25%.

**Save to AnimationData** changes the shared motion. On a stock bear, `AttackLeft1` and its mirrored partner both use key 4. Restart and try both directions.

## 5 · Move HitFrame and edit motion keys

Select a horse and choose **F6 → AnimationData → Attack2 → Event time**. Use **< / >** to find **HitFrame**. Times are seconds from the start of the clip.

![HitFrame at 0.56667 seconds with a draft time of 0.90000 and a resolved HKX source](../screenshots/creature-guide/event.png)

In this example the cached time is **0.56667 s**. The slider stages **0.90 s**. Replay the original and note **Last received**. Choose the save scope, wait for confirmation, restart and repeat the attack. The receipt is measured on a game update and can differ slightly from the authored time.

| Save action | Use it when… |
|---|---|
| **Save synchronized** | Both the HKX source and the cached time should move together. This is the default. |
| **Save HKX only** | Only the animation annotation or behavior trigger should change. The cache may then disagree. |
| **Save cache time only** | Only the cached entry should change. The playing clip still sends its original event. |

A source may be an annotation in the animation or a trigger in a behavior. Enter an absolute time even for a trigger stored relative to the end. Stay between neighboring events. If the owner is missing, shared or ambiguous, the editor blocks the source edit.

### Other fields

**Cached playback** changes the cached rate. **Motion duration** redistributes movement key times. **Translation X/Y/Z** edits one position key; **Rotation yaw delta** turns one rotation key in degrees. Use **< / >** to select a key. These are file edits; only **Travel scale** has a live motion preview here.

## 5A · Sync sound effects to animation

Match the sound’s **audible attack** to a visible gesture, such as a hoof touching ground. Silence or a soft lead-in can put that attack well after the start of the file.

![First 0.6 seconds of the stock horse attack: SoundPlay at 0, weaponSwing at 0.333, preHitFrame at 0.400 and HitFrame at 0.567 seconds](../screenshots/creature-guide/sfx-timing.png)

### Find the cue in Skyrim

1. Select a horse with **F10**. Open **F6 → AnimationData → Attack2 → Event time**. Use **<** or **>** to select **SoundPlay**, then click **Replay attack**.
2. Find `SoundPlay.NPCHorseAttack` under **HKX track**. The suffix identifies the sound. **Clone** is the same cue in the running game, not a second playback.
3. Read **Last received**. Both test horses received the **0.000 s** cue at **0.0167 s**, one game update later. This measures event delivery, not audible onset.

Move **SoundPlay** for the call. Leave **HitFrame** at **0.567 s** to preserve combat timing.

If a clip has several **SoundPlay** entries, match the **Cached** time and the sound name on **HKX track**. **Last received** shows the latest event with that name, even if you selected an earlier occurrence.

### Measure the offset

Record several passes at **1×** with synced audio and video. Keep the camera distance fixed. In your DAW, mark the gesture and the first clear attack in the waveform. Divide the gap in frames by the recording’s frame rate.

| At 60 fps | Correction |
|---|---|
| 3 frames early | Add **3 ÷ 60 = 0.050 s**. For this horse, try **0.000 → 0.050 s**. |
| 3 frames late | Subtract **0.050 s**. Already at zero? Check the sample’s lead-in. |
| Varies by take | Compare the attacks of the sound variants before moving a shared cue. |

### Save and listen again

Set the **absolute time in clip seconds** between neighboring events. **Event time** has no live preview. Choose **Save synchronized** to update the shared HKX and cache together. **Save cache time only** leaves the trigger in place.

Restart Skyrim and replay. Compare **Last received** and the new recording with the original. If the event moved but the sound is still late, check the sample and playback latency. Use your DAW for audio edits and the Creation Kit for sound assignments.

## 6 · Change how the AI predicts a hit

Open **Attack sets** near a creature engaged in melee. This editor changes **MovingAttack**, the choice between using movement at the hit and estimating travel from attacker speed.

![Horse attack set showing its race owner, HitFrame and AI confirmed for a change from 0 to 1](../screenshots/creature-guide/sets.png)

1. Keep **Follow race owner** checked. Check the hands, owner, set and event. For a horse, try `attackStart_Attack2`. The first mapped clip is the one the AI checks.
2. Wait for a **last melee observation** with a positive HitFrame. An animation being loaded or replayed does not establish that the AI evaluated it.
3. Choose **Preview attacker speed** or **Preview hit translation**. Watch **Pending AI check**. Give the same actor another chance to evaluate the attack with the same hands.
4. **AI confirmed** means the AI read the new prediction. Compare with **Undo preview**. Wait for the next evaluation after undo as well.

**Save shared SetData** becomes available after confirmation. It changes that mapping for all its users on restart. It does not change the damage, hit time or animation. If the attack has no matching owner or combat ends before another check, leave the file alone and try again in a suitable encounter.

## 7 · Replace an HKX while Skyrim runs

Select a horse and choose **F6 → Live HKX → Attack2**. This swaps a clip for one actor while the game is running. Use an animation HKX, not a skeleton, behavior graph or entire project.

Let the horse settle before comparing two attacks. The outgoing clip can still be blending after the actor returns to idle. Two branches can also play the same file: changing that file affects both branches when you save.

**Mounting and dismounting are paired animations.** Each uses its own shared HKX with a combined rider and horse skeleton. The single-actor workflow below does not support these files.

![A live animation sample on the selected creature](../screenshots/creature-guide/live.png)

At **0.667 s**, the edited horse’s center of mass is 7 units higher: **110.554** versus **103.554** on the control. Compare the same bone at the same time.

### Export the original

1. Click **Start editing**. Confirm the target ID at the top of the panel. To move the preview to a different horse, select its row and choose **Preview on this actor** or press **F8**.
2. Click **Replay attack** or press **F7** where offered. This asks the highlighted horse to attack; selecting a second horse lets you replay the original without moving the preview. For other clips, let the creature play the movement. A compressed original must play so Skyrim can sample it. Repeat if the frame counter stops before the end.
3. Wait for export to finish. In Windows Explorer open `%LOCALAPPDATA%\HavokLiveEditor\Work`. Match the exact filename under **Watcher**. Every session has its own file.

### Replace the working copy

Keep the original export as a template. Save an edited **Skyrim SE interleaved (uncompressed) HKX** over the watched file, or copy a compatible replacement to that exact path. Keep the name and extension. Leave the game running. Do not copy it into `Data` for a preview.

Return to Skyrim and play the clip again. **Revision** shows a validated file. **Waiting for matching clip sample** means the actor has not used it yet. Look for **Preview** on the target, then toggle **F8** and compare with **Original**. Another actor using that binding should remain on **Original**.

You can switch between first and third person to check the pose from another angle. The preview stays on the selected horse.

After loading a save, reopen **F10 → F6** and select the actor and clip again. Use the new **Watcher** path. A binding number belongs to the current character file, so match the clip by name when comparing two setups.

### Edit the pose in Blender

**Development build.** After the original finishes exporting, click **Export pose FBX**. Use the `.fbx` next to the working HKX. The FBX holds a hierarchy of animated **empties** so Blender can preserve each joint’s local axes.

1. Start an empty scene. Set **Unit Scale** to **0.01** and the frame rate to **30 fps**. Import with **FBX** and set the animation offset to **0**. Set the scene range to the first and last keys. For HorseProject Attack2 use **0–40**.
2. Select the empty whose name ends in `Horse_COM`. Try a small change to local Z on a few keys. Keep the names, parenting and scale. Leave the working HKX alone while editing the FBX.
3. Export over that FBX. Include **Empty** only. Choose **Y Forward**, **Z Up**, **Apply Scalings → FBX Units Scale**. Bake animation with **Sampling Rate 1**, **Simplify 0**, **NLA Strips** and **All Actions** off.
4. Click **Import pose FBX**, then **F7**. Compare the same frame with **F8**. Repeat steps 2–4 as needed. Import writes the pose into the working HKX; duration, events, float tracks and extracted motion come from the HKX. **Save shared HKX** is the separate disk change for all users.

This exchange supports normal 30 fps clips up to 120 seconds and rigs up to 256 bones. A changed working HKX requires a fresh export in a new Live HKX session.

![Imported Blender edit at 0.683 s. The selected horse is seven units higher than the control.](../screenshots/creature-guide/pose-fbx.png)

## 8 · Check a replacement and save it

The safest first edit is a small pose change with the original duration, track layout and events. Change timing only after that file plays correctly.

### Compatibility checklist

- Keep one animation and one binding. Preserve the skeleton name, blend type, track counts, bone order, float slots and mappings. Keep rotations normalized and all values finite.
- Keep annotation tracks, text, count and order. Moving an annotation requires a unique supported source. If present, keep compatible extracted motion and align its duration to the animation.
- Use at least two frames and stay within **32 MiB decoded**. Compatible uncropped clips without forced duration may run from **¼ to 4 times** the original duration. Use the original length if the clock or trigger check fails.
- Skyrim can export a loaded spline clip. Replacements must be **interleaved**. A file saved in another format with an `.hkx` extension is still incompatible.

### What the status means

| Panel message | Next step |
|---|---|
| Play the clip to export | Confirm the project, target and clip. Let the actor perform it in view. |
| Rejected | The last valid revision stays active. Correct the file and save it again. |
| Waiting for matching clip sample | Play the selected clip with preview enabled. Check the target ID. |
| Incompatible live clock or trigger | Restore the original duration and annotation times. Try the pose change alone. |
| No shared save control | A file used across projects is preview-only. |

### Make it persistent

After confirming the target sampled the current revision, click **Save shared HKX**. The editor writes the animation only. It leaves AnimationData travel, cached events and attack sets separate. Check each affected clip on a fresh game launch.

**Roll back saved HKX** restores the previous disk state during this session. The actor can still show the local preview. Turn off **Preview actor** to compare, then restart.

![After restart both horses read the edited height of 110.554 from the shared file](../screenshots/creature-guide/shared.png)

After restarting with the edit saved, both horses read **110.554**. **Original** means the clip Skyrim loaded at launch, which now includes the shared change.

## 8A · Measure a steady gait

**Development build.** Open **F6 → SpeedData** on a stock dog, wolf or horse. Choose a forward curve and an interior point. For example, on a dog select state 30, heading 0, point 4. Its target speed (Y) is about 55.48 units per second.

1. Watch the animal move straight on level ground near that goal for at least three loops. Open **Stride calibration** and click **Measure recent strides**. If it cannot find a steady run, check for turns, mixed clips or a changed pace.
2. Scrub **Update**. The four markers show foot height and the last joint when available. Green indicates estimated support. An asterisk marks a foot projected from its parent bone. The IK mask follows the driver's leg order. Zero reported legs means no active driver was observed.
3. Compare measured drift with the estimate for the suggested X. The estimate assumes the same travel speed and a different animation rate. **Preview measured fit** is available only if all three contact estimates improve and the current draft is clean. Use F8 to compare or Undo to revert.
4. To keep the point, use **Save to SpeedData**. After restarting, repeat the same route at the same pace. Compare the world speed, clip clock and measured drift. A smaller predicted number alone does not confirm an improvement.

![DogProject after reloading the saved curve, with foot markers and measured drift](../screenshots/creature-guide/dog-cold.png)

In this example, X went from 71.5 to 71.2. After restart the dog still moved at 55.16 units/s. The middle estimate fell from 10.65 to 10.31 units/s. The panel found no further consistent gain.

## 8B · Follow an attack through the behavior graph

**Development build only.** Select a creature and open **F6 → Behavior**. The graph decides which animation plays. **States** shows the active branches and the clip’s binding, its slot in the character’s animation list. **Source** identifies the behavior file behind each node.

1. Select **Event**, choose `HitFrame` and click **Arm trace**. Let the creature attack. On a stock horse you can click **Replay Attack2**. The display stops on the first matching sample while the game continues.
2. Scrub back to the start. In **Signals**, look for the input that changed the state. On the horse, `attackStart_Attack2` leads to state 21, nested state 1, and Attack2 on binding 1.
3. Click **Go live**. When the horse is idle, try **Preview Attack2 → Attack1 once**. Check for nested state 0 and Attack1 on binding 0. Replay Attack2 to see the original choice again.

![A private choice took the first horse to Attack1 on binding 0](../screenshots/creature-guide/graph-private.png)

### Compare behavior files without restarting

The [paired live laboratory](graph-debugger.md#live-creature-revisions) runs
from the development launcher. Choose a resting clip or stable rest state,
an input and a clip to measure. Each revision replaces A's graph at rest,
replays the input on A and B, then restores A. Follow `live.jsonl` for
measurements, including optional world markers. The F6 horse commands below
are separate from this launcher.

For new project-local BOOL or REAL variables, [declare each addition](graph-debugger.md#insert-local-variables-in-a-live-revision)
with `--local`, e.g. `--local labWeight:real`. The lab checks shifted
indices on both actors and after restoration. New graphs start with their
own values. Other symbol changes still require a separate baseline.

For numerical tuning in any action, prefer the [direct sandbox loop](graph-debugger.md#direct-numerical-tuning).
Measure, update a bounded actor-local input and check the next result
while the action continues. Freeze values before the final comparison.

On Linux, use `./skyrim-session.sh --slot lab-a …` for a
[private Wine lab](graph-debugger.md#named-linux-labs). The game archives
are shared read-only. Connect from the host using the printed trace path.
Two independent tuning runs can play at once in `lab-a` and `lab-b`.
Each slot leases a borderless window in a 2×2 grid. `lab-a` and `lab-b`
prefer the top row, `lab-c` and `lab-d` the bottom row. Press **F11** in
the focused window to switch between the status line and the HLE panels.
Prefix the command with `SKYRIM_QUADRANT=1` through `4` to select a cell
in reading order, or `SKYRIM_QUADRANT=off` to opt out.
Use an exclusive run to judge real-time smoothness.

For AI encounters a private lab can [run an exercise between swaps](graph-debugger.md#run-a-sandbox-exercise-between-swaps)
with a separate opponent. Wait for combat to end and the subject to settle
before switching. The ordinary paired command still plays one named input.
An open series accepts another edit after a restored trial. Finish on the
baseline and export the selected source assets after checking the trace.

### Add a reusable action on a stock horse

Open **New Attack2 action**. Keep `HLE_Attack2` or copy a name and click **Paste name**. Use `HLE_` followed by letters, numbers or underscores, up to 56 characters total.

| Choice | Result |
|---|---|
| Transition only | Another input for the existing Attack2 state |
| Nested state + hit event | State 2 plays the same clip and sends `<name>_Hit` at HitFrame |
| Referenced state + hit event | The same branch in a separate `HLEProbe.hkx` |

**Try branch once** plays the chosen layout on the selected stock horse. Start at rest, off the mount. The editor uses temporary project files and test event names, then restores the original graph when the attack and its blend finish. If the horse stays busy before the preview, the request expires. The new event names take effect with the shared save.

Look for **Original graph restored** and the separate playback check. F6, F10 and End wait for a safe return to the original graph. If you load a save during the test, reopen F10 and select the actor again.

![The temporary branch on horse FF000808 plays Attack2 on slot 1](../screenshots/creature-guide/branch2.png)

![The same horse back on its original graph, with HitFrame and the marker verified](../screenshots/creature-guide/branch-back2.png)

**Save shared behavior** writes `meshes\actors\horse\behaviors\HorseBehavior.hkx` and, for the last option, creates the child alongside it. Restart Skyrim, open Behavior again and click **Replay HLE_Attack2** (or your chosen name). Check **Signals** for the hit event. Another mod or script can request the new action. Adding it does not change the AI’s attack selection. Use **Restore last save** to undo both files together.

![After restart HLE_Attack2 enters nested state 2 and plays Attack2 on binding 1](../screenshots/creature-guide/graph-hit.png)

## 8C · Change which idle a creature chooses

**Development build.** Select a horse with **F10 → F6 → IDLE**. The left panel shows the record that wins in this game. The right panel follows the live graph. Changing the draft does not change the loaded game.

1. Choose **HorseIdlePawing**. Check **Winner**. The parent is the branch for an unridden horse. **Previous** determines which sibling gets a chance first. **First** puts this record at the head of that branch.
2. Expand **Selection model**. Leave the actor still, out of combat and unridden. At a fixed roll of 50 the stock pawing checks fail. Change both **GetRandomPercent** limits to 100. Click **Test selection**. Try **Ridden** too, then **Revert draft**. The model uses the same roll for every test; Skyrim can roll again or skip an idle that just played.
3. To keep an edit, choose **Export HLE-Idles.esp**. This creates a separate plugin in `Data`. Close Skyrim, enable the ESP after its masters and other idle edits in your mod manager, then restart. Check **Winner** again.
4. Let the horse stand. Under **Signals**, read the checks from bottom to top. Hover over the IDLE result for actor, target and winner. Look for `idlePawing` and a state change. Check **Nodes** at the same time for `Idle Pawing.hkx` (stock slot 13). Selection alone does not prove playback.

Paste a graph event or a behavior path such as `Actors\Horse\Behaviors\HorseBehavior.hkx` from the clipboard. Keep the existing timing and flags unless you intend to change them. The editor supports simple subject/target comparisons, up to 16 conditions and moves within a single tree. Unsupported records are read-only. Export requires full masters and a free filename.

![HLE-Idles.esp wins on the left. On the right, draw 1323 selected Pawing and entered state 7. Slot 13 has reached 0.667 seconds.](../screenshots/creature-guide/idle-pawing.png)

**Undo the export:** before restarting, use **F6 → Restore last save**. If the patch has been loaded, close Skyrim, disable the patch and move it outside `Data` or hide it in your mod manager. Restart and use **Restore last save** to close the journal. Skyrim can keep even an inactive ESP open.

## 9 · Restore files and troubleshoot

Asset saves write loose files under `Data\meshes`. The IDLE patch goes directly under `Data`. The original archive is never repacked. A mod manager may route the writes to an enabled mod or its output folder.

| Editor | File under `Data\meshes` |
|---|---|
| SpeedData | `speeddatasinglefile.txt` |
| AnimationData | `animationdatasinglefile.txt` |
| Attack sets | `animationsetdatasinglefile.txt` |
| Live HKX or event source | The matching `.hkx` under `actors` |

Use a writable test profile. The editor reads **Skyrim - Animations.bsa** plus visible loose overrides. If another archive supplies a replacement, first make its winning files available as loose files. Check MO2’s **Overwrite** or your manager’s deployment destination before changing profiles.

### Undo a shared save

1. Keep the same profile and load order. Press **F10**, select an actor and open **Creature tools** with **F6**.
2. Under **Last shared save**, choose **Restore last save… → Restore files**. This restores the latest shared edit across all creatures, regardless of the selected actor. Wait for confirmation and restart Skyrim.
3. HLE restores a previous loose file or removes the override it created. It checks the current files against the saved versions. If another tool changed them, compare the affected files before proceeding.

Backups live in `%LOCALAPPDATA%\HavokLiveEditor\History`. Keep them when removing the DLL. Removing the plugin does not undo shared edits. AnimationData, attack sets and Live HKX allow one shared save per capture; SpeedData can save successive points.

### If the overlay does not respond

- **No panel:** check the file version, installation path and `getskseversion` in Skyrim’s console. Check `Documents\My Games\Skyrim Special Edition\SKSE\skse64.log`. Close the console before using the editor.
- **No actor:** move closer, wait for movement and press **F10** to see all actors. A similar-looking creature can use a different graph.
- **A save looks unchanged:** restart, check the winning loose file and repeat the same gait or attack. A cache generator or another mod may have replaced your edit.
