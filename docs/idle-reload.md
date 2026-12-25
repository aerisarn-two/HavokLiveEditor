# Live creature HKX preview

[Deer baseline](../screenshots/2026-12-24-deer-baseline.png) ·
[Deer preview](../screenshots/2026-12-24-deer-preview.png) ·
[Runtime evidence](../research/README.md#creature-hkx-reload)

## Actors panel

From `~/Dev/skyrim`, start with a working file outside the game's `Data` directory:

```bash
source ./native-env.sh
bash HavokLiveEditor/build.sh
python3 HavokLiveEditor/research/actors.py --project DeerProject \
  --reload-hkx CLIP_Idle_Default --export build/havok-live/deer.hkx
python3 HavokLiveEditor/research/actors.py --project DeerProject \
  --reload-hkx CLIP_Idle_Default --watch build/havok-live/deer.hkx
```

`--export` creates a new, editable SE interleaved file from the winning
loose animation or archive asset. Use the exact clip generator name. The
launcher prints the binding, bone and other clips using this animation.
`--watch` opens a third-person session with two actors. For the deer pair
WineDbg disables detection in that disposable process so they stay nearby.
For a replayable attack use `--project HorseProject --reload-hkx Attack2`
in both commands, then **Replay attack** in the panel.

1. Save from the external editor over the working path. The watcher takes
   two matching snapshots at least 12 ms apart. A failed parse or validation
   leaves the previous revision active and blocks saving the failed edit.
2. Check the actor ID, path, binding and revision. **Waiting** means the
   selected actor has not sampled the change. **Preview** means the sampler
   used it. Compare local Z before blending with the scene node Z. If the
   clip isn't active, the panel shows how old the last sample is.
3. Toggle **Preview actor** for A/B. To retarget, select the other creature
   and click **Preview on this actor**. All matching uses of this binding on
   the target can be affected. Other actors keep their loaded resource.
4. **Save shared HKX** replaces the winning loose file, or creates it at
   the same asset path on the first archive-only save. This writes the
   validated working bytes, retaining their codec. A new process sees
   the saved file on all users. **Roll back saved HKX** restores the
   previous bytes or removes the first loose copy. Preview remains local.
   One shared save per session. **End** exits; the automatic capture
   limit is 6,500 graph updates.

The terminal prints the recovery journal under `build/havok-live/hkx-history`.
After exiting, `python3 HavokLiveEditor/research/animation_write.py --rollback
<path-to-event.json>` restores a saved installed HKX if it still matches.

### Compatibility and timing

- One animation and binding per SE spline or interleaved HKX. Keep the
  skeleton, track counts, order, blend hint and maps. A name and implicit
  track indices cannot prove that a foreign rig uses identical bone order.
  Start from the exported file. Explicit mappings must fit the resolved rig.
  Float tracks and default Z-up/Y-forward extracted motion are decoded.
  The decoded revision limit is 32 MiB. Edited poses must be finite with
  normalized rotations. The fast path applies to same-layout transform edits;
  decoding a new spline also runs Mopper and can take longer.
- Clock changes preserve normalized phase on compatible uncropped clips
  without enforced duration. Allowed duration: ¼–4× the loaded duration.
  Annotation count, track and text must be retained. Preserve grouped
  stock times as-is or keep edited times ordered within the clip.
  Retiming requires a single clip owner and a matching
  absolute annotation trigger. The event readout uses the original clip
  clock for actor receipt; HKX time and cached event time are separate.
- This is an **HKX-only** save. For synchronized cache and source changes
  use the [AnimationData editor](animation-data.md). Extracted translation
  from the clip is distinct from AnimationData travel or world displacement.
  Cross-project files are preview-only, with retiming of annotations disabled.
  Ambiguous bindings and incompatible live controls block the operation.
  Runtime evidence is specific to the tested clips.

### Reproduce

```bash
python3 HavokLiveEditor/research/reload_trial.py
python3 HavokLiveEditor/research/idle_reload.py --smoke --deer --screenshot
python3 HavokLiveEditor/research/actors.py --reload-smoke pose
python3 HavokLiveEditor/research/actors.py --reload-smoke duration
python3 HavokLiveEditor/research/actors.py --reload-smoke event
python3 HavokLiveEditor/research/actors.py --reload-smoke motion
```

`reload_trial.py` uses `build/havok-live/projects.json` and the installed
archives to inventory and decode representative clips without launching
Skyrim. It writes `reload-inventory.jsonl` and `reload-coverage.json`.
Use `--offline` instead of `--smoke` for `idle_reload.py`, or append
`--offline` to an Actors smoke command, to verify its saved evidence.

## Original HorseProject / Idle pose-only probe

[Original](../screenshots/2026-12-24-idle-baseline.png) ·
[Preview](../screenshots/2026-12-24-idle-preview.png) ·
[Runtime evidence](../research/README.md#horse-idle-hkx-reload) ·
[Binding and sample path](../research/animation-sets.md#idle-resource-lifetime)

From `~/Dev/skyrim`, with the stock animation archive and the workspace
Wine environment:

```bash
source ./native-env.sh
bash HavokLiveEditor/build.sh
python3 HavokLiveEditor/research/idle_reload.py --export build/havok-live/horse-idle.hkx
python3 HavokLiveEditor/research/idle_reload.py --watch build/havok-live/horse-idle.hkx
```

`--export` creates a **new** interleaved HKX. Keep a copy to reset the
pose. `--watch` opens a short third-person QASmoke session and reads the
file at startup and after changes. Save over the same path, preferably
by atomic rename. **End** exits early. The capture ends automatically
at 6,500 graph updates; start another session to continue editing.

- The first spawned horse is the initial preview target.
  Selecting a different Actors row alone does not redirect the edit. The
  second horse is the control. Both use the stock animation until a
  valid revision reaches the sampler.
- **Revision** means accepted by the plugin. **Preview** means the
  sampler actually used it. **Sample** and **Scene** are `Horse_COM`
  local Z before blending and on the scene node, respectively. They
  can differ during a transition. A horse may leave Idle; the last
  sample goes stale and the edit waits for the clip to play again.
- Only translation and unit quaternion edits inside the existing
  transform array are supported. Keep the root, scale, padding, track
  order, binding, duration (4 s), frames (121), tracks (53) and empty
  annotations intact. An arbitrary re-export can change the layout and
  be rejected. Check the console for the reason. A truncated file or
  deletion leaves the last accepted pose in use.
- Restore the exported file for the original pose, or write the exact
  stock compressed bytes to resume the engine's original spline sampler.
  The watcher never writes the supplied file. Preview does not install
  a loose override. A loose `meshes/actors/horse/animations/idle.hkx`
  loaded at startup affects **both** horses.

For a reproducible test run:

```bash
python3 HavokLiveEditor/research/idle_reload.py --smoke --screenshot
```

It writes disposable Data only, tests two
different offsets, rejects a truncated write and rolls back twice.
Use `--offline` to replay the recorded checks. Logs and JSON are in
`build/havok-live/idle-watch.*` or `idle-reload-smoke.*`.
