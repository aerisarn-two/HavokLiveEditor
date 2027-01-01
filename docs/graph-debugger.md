# Creature graph debugger

[Italian manual](manuale.md) · [English manual](manual.md) ·
[Runtime evidence](../research/README.md#behavior-graph-trace) ·
[Horse transition](../screenshots/2026-12-24-graph-horse.png) ·
[Bear predicates](../screenshots/2026-12-24-graph-bear.png) ·
[Clock step](../screenshots/2026-12-24-graph-step.png) ·
[Added edge](../screenshots/2026-12-24-graph-transition.png)

The development DLL includes **F10 → actor → F6 → Behavior**. The actor
picker resolves the selected project, then follows the character's entry
point and referenced behaviors. **Hold trace**, **Arm trace**, **States**,
**Signals**, **Variables**, **Nodes** and **Source** operate on those
snapshots. The stock horse also has clock controls and a private one-shot
transition. See the [standard SKSE guide](manual.md) for shared saves.
The released v0.2.0 predates this tool.

### Follow an IDLE choice

Open **F6 → IDLE** on the subject and let the game choose an action. Arm the
event trace on `idlePawing` for the horse example. Read **Signals** from
the bottom up. A PASS or FAIL is Skyrim's result for a record's full
condition list. The IDLE line reports the root and recursive candidate;
hover for actor, target, root parent and winning file. `00000000` in the
result column means that search found no candidate. A caller can still
discard a candidate or advance a sequence. **Test selection** uses the
draft and simulated inputs; it never sends a graph event.

Look for a loaded set index or miss independently of dispatch. No observed
lookup means unknown; a match says nothing about file readiness. Check the
event and changed state on the same actor and graph, then the active clip
and advancing local clock under **Nodes**. Use **Source** to compare its
binding with the character slots. Trace retirement ends that comparison.
See the [IDLE workflow](manual.md#8c--change-which-idle-a-creature-chooses)
for export and restart.

### In-process structural preview

The worker builds the requested topology from the selected stock horse,
walks the private project again, checks each slot and holds the staged
files for the preview. Switches are requested on the game thread. The
selected stock token must still belong to the actor. A quiet manager is
required both ways. The input and hit marker use private test slots 132
and 46, while **Save shared behavior** creates new names for cold loading.
The preview never overwrites the active project, character or behavior.
At exit the renderer closes callback admission and holds the file lease
until the game thread finishes with the clone. A surviving private clone
must pass the same quiet-state checks before restoration. Deactivation
invalidates its identity even when graph recording is off.

## Live creature revisions

### Named Linux labs

The workspace launcher accepts `--slot NAME` before the command. Use a
different name per driver (1–16 lowercase ASCII letters, digits, `_` or
`-`, starting with a letter or digit). For example, replace the first line
of the horse command below with:

```bash
./skyrim-session.sh --slot lab-a python3 -B HavokLiveEditor/research/live_graph.py \
```

Keep the outer command in the foreground. An unnamed session takes the
exclusive workspace lock. Named sessions share that lock and have an
exclusive per-name lock. `--try` returns 75 if busy; a nested invocation
cannot change slots. [Two simultaneous games](../research/README.md#named-linux-labs-on-17104)
were verified with a graph swap exercise in one and a direct input loop
in the other. Keep each subject and its control in the same game. Compare
animation steps across runs; measure real-time frame pacing in isolation.

With `xrandr` and `xprop`, the launcher divides the primary monitor's
usable area into four cells. Each game gets a borderless 16:9 window.
`lab-a`, `lab-b`, `lab-c`, `lab-d` prefer top left, top right, bottom left,
bottom right respectively. Other names and occupied preferences take the
first free cell. Set `SKYRIM_QUADRANT=1` through `4` before the command to
require a particular cell (busy returns 75), or `SKYRIM_QUADRANT=off` to
use the existing profile. The supervisor holds the lease through cleanup.
The launcher's copy of `SkyrimPrefs.ini` is temporary. `SkyrimCustom.ini`
alone cannot constrain the game's window size.

Automatic lab views show a status line with slot, project, clip and
counter. **F11** on the focused window toggles the full HLE panels.
Rebuild private probes using the current `native/inspector.cpp` to get
this overlay. The manual locomotion controls retain their full panel.

The companion scripts `skyrim-session.sh`, `native-env.sh` and `debug-skse.sh`
live at the workspace root. They set up the locks, preserve the slot's
`WINEPREFIX` and copy the staged plugin into the sandbox before launching
the debugger. Use the launcher rather than invoking `slot.py` directly.
Linux needs `bwrap`, unprivileged user/PID namespaces and the local Wine
toolchain. The desktop and GPU stay visible. The stock game is mounted
read-only, and the sandbox links to the executable and archives. Each
slot initializes about 1.2 GiB of Wine files once, with its own registry,
Documents, settings, saves, SKSE logs, cache, temporary files and `/proc`.

Inside the lab, `build/havok-live` is a private bind mount. Outside it,
use **the path printed by the driver**, `build/slots/NAME/havok-live/…`,
to contact the live socket or read the trace. Control clients run outside
the launcher. The game directory and temporary INI go away on clean exit.
Inspect leftovers before reusing a slot. Native tool builds are shared
read-only; keep project builds and output names distinct. The slot isolates
runtime paths, not arbitrary writes elsewhere in the workspace.

To check two slots at once without starting a game, run from the workspace:

```bash
python3 -B HavokLiveEditor/research/check_slots.py lab-a lab-b
```

### Live graph socket

The Linux lab can stream the selected creature pair to a debugger. From the
workspace, build the development plugin with `bash HavokLiveEditor/build.sh`
while the shared build is free. Start a trial:

```bash
./skyrim-session.sh python3 -B HavokLiveEditor/research/graph_stream.py BearProject
```

In another terminal use the **printed** path, including the slot directory.
Choose the Tk viewer or the standard-library text client:

```bash
python3 -B HavokLiveEditor/research/graph_view.py /path/to/graph.sock
python3 -B HavokLiveEditor/research/graph_client.py /path/to/graph.sock
```

The viewer follows A (subject) or B (control). Colored lanes show active
clips over 180 updates. Brown shading marks zero delta. The strip below
spans the entire capture, with orange ticks for state changes. Drag either
strip or use the arrows to scrub. Click a signal to inspect the first
following update. The lower pane shows up to 80 preceding signals. The
tables highlight new nodes, changed states and changed variable words.
`Latest` returns to the live cursor. Only there, on A, can you select an
event and press **Notify**, or control the clock. Scrubbing never sends a
command. The Tk window remains available after the trial for inspection.

Pass `stream.jsonl` instead to read the recording. The driver also writes
the normal HLE `trace.json`, motion rows and debugger log. After the trial
it compares the entire native graph trace with the stream. To automatically
exercise the socket, add `--exercise attackStart_Attack2` to the **driver**
command. It sends a notification and tests hold, single step and resume.
For another creature, supply its project stem, optionally `--actor-base
HEX:Plugin.esp` and `--graph-plugin Plugin.esp` as in `--inspect-graph`.
Use an installed project with a merged animation cache. The test uses two
instances in QASmoke with detection off and a fixed step. `--dll PATH`
selects a private lab build. The standard in-process plugin has no listener.

#### Wire format v1

Unix stream socket in a private run directory, UTF-8 JSON Lines. Up to
eight clients. Each connection starts at the beginning of the bounded
capture, including on reconnect. A slow reader has its own cursor. The
game never waits for a reader. Keep reading during commands.

- `hello`: `version`, `project`, `entry`, `builds`, `operations`, `files`.
  The index can be larger than 64 KiB. File owners start at 1. Node
  `source` is one-based over all `files[].nodes[]` in order. Zero means
  unresolved. Use file hash and node offset for source identity.
- `frame`: HLE graph frame including raw variable words, nodes, local
  clocks, `dt`, actor position and `subject`. Identify an update by
  `(actor,graph,step)`; `draw` can repeat. Node kind 1 gives current state,
  2 gives clip binding. A vector word is an index, not its coordinates.
- `signal`: HLE event, predicate, blend, control or other graph signal.
  `owner` selects the local event table. Resolve a machine clone in a
  neighboring frame from that actor, respecting retirement. An event can
  traverse several machines without changing any state.
- `order` is contiguous across frames and signals, starting at 1.
  `end` includes `clock` and `complete`. Treat missing end, a gap,
  `complete:false` or an overflow as an incomplete trace. Lab limits:
  2,400 draws, 6,500 survey updates or earlier manual exit. This is a
  bounded development capture, not continuous world recording.

Commands are one JSON object per line (at most 4 KiB). Take `actor` and
`graph` from a current **subject** frame. Send one command at a time:

```json
{"id":1,"actor":"FF000803","graph":17,"op":"notify","event":"attackStart_Attack2"}
{"id":2,"actor":"FF000803","graph":17,"op":"hold"}
{"id":3,"actor":"FF000803","graph":17,"op":"step"}
{"id":4,"actor":"FF000803","graph":17,"op":"resume"}
```

Use increasing positive 31-bit IDs per connection. `error` rejects an
input, `queued` assigns a session-wide `serial`. Wait for the broadcast
`signal` with `kind:"command"` and that serial. It carries the original
`request` and game-thread `ok`. The sandbox accepts the first actor only,
one active root graph, and unique authored root events. A command expires
after 15 draws. Confirm the result in subsequent frames. `notify` returns
the engine's notification result, not a guarantee of a transition.
`hold` substitutes zero delta on that graph; events and the world continue.
`step` admits the next positive delta and re-arms hold. Both leases expire
after 120 draws. A `control` signal reports original and effective deltas
in `phase` and `weight`. In command, stream clock and `randomState`
signals, `clone` contains the graph token. Replay does not send inputs
back to the game.

The sandbox emits `randomState` before each indexed frame with a graph
generator. Join `(actor, clone, key)` to `(actor, graph, step)`; draws
and adjacent line numbers are insufficient. `before` is the generator's
original unsigned seed, **not** the previous frame's word. `after` is
the current unsigned word at graph update return, before the event pump.
Initialize offline playback from the first seed and compare every current
word without copying it back. Older recordings lack these signals.

### Direct numerical tuning

Prefer a direct loop during **any** running exercise. The sandbox adapter
in `native/live_inputs.h` is independent of the action and rig. Prepare
private, unbound REAL inputs in the authoring graph and verify their types,
names and consumers before starting. On the game thread, construct one
`calibration::LiveInputs<N>` per subject and graph generation with the
allowed names, ranges and maximum increments. Supply fresh identity and
draw, eligibility, actor getter and setter, and a policy returning the
target array from the current values and latest measurement.

The policy can track an error, hold a manual target, return the current
values to freeze, or return `initial()` to roll back gradually. With
eligibility false the loop still checks ownership and values but never
writes. Stop using a loop on any error. Reject duplicate or stale draws,
changed actors, generations, unexpected values and failed readback. A
partial write attempts rollback; `rollbackFailed` invalidates the run.
Check the effect on the next pose or event and the unchanged control.
Freeze and measure again before persisting the chosen defaults. A live
setter receipt alone does not establish a successful correction.

This is a fixture API. The exercise supplies the sensor and decides which
inputs are meaningful for gait, turning, swimming, recovery, idles or
attacks. Structural changes still use a quiescent manager swap.

### Exposing graph constants for a live exercise

Use the research Replay build with a **single owned behavior HKX**. Choose
up to 32 targets before launching the private lab. Example `profile.json`
(replace the hash and node names with those from the source graph):

```json
{
  "sourceSha256": "lowercase SHA-256 of the original behavior",
  "inputs": [
    {"name":"hleTuneBrake","member":"literal","node":"Cadence","assignment":"stride","index":1,
     "initial":0.25,"low":0.1,"high":0.35,"step":0.025},
    {"name":"hleTunePivot","member":"duration","node":"BrakeToPivot",
     "initial":0.45,"low":0.28,"high":0.6,"step":0.04},
    {"name":"hleTuneLayer","member":"weight","node":"Layers","index":1,
     "initial":1,"low":0.1,"high":1,"step":0.1}
  ]
}
```

`literal` selects a zero-based numeric token of a variable assignment in
an enabled evaluate-expression modifier. In `stride = clamp(stride, -0.25, 1)`
the brake token is **0**, not 1; in `stride = clamp(stride+0.12, -0.25, 1)`
it is 1. Signs remain operators. `duration` is positive seconds on a named
blending transition effect (all edges sharing it). `weight` selects the
zero-based child of a direct blender, range 0..1. No parametric axes,
shared children, already-bound members or behavior references. Use distinct
names beginning with `hleTune` and an uppercase letter.

```bash
dotnet "$REPLAY" . --tune-graph original.hkx profile.json preview.hkx preview
dotnet "$REPLAY" . --tune-graph original.hkx chosen.json candidate.hkx bake
```

Both commands require a new destination. Preview inserts REAL variables
at the original values and prints a JSON receipt. To integrate the preview
command into an exercise, call `research/tuning.py:prepare` **instead** of
running it by hand. Stage `trace/preview.hkx` in the private sandbox, check
the receipt hash, then:

1. Load `game/hle-tuning.txt` once with `native/tuning_profile.h:TuningProfile`
   and the subject, control and graph generation. Verify both managers and
   active graphs every draw. Pass an actor-aware reader, A-only writer and
   sensor eligibility to `tick`; discard the series on false. Append paired
   readbacks with `append` at nine significant digits.
2. Verify the session marker. Pass the latest A values and e.g.
   `["hleTuneBrake=.21"]` to `targets`. `enqueue` writes a numbered file
   atomically. The adapter dispatches `tune` with the remaining stream to
   `set`, or calls `freeze` / `reset`. Log the accepted serial. A target
   ramps over eligible draws; wait for stable readback before another edit.
3. Use `contacts` on a contiguous fixed interval **after** the ramp. Pass
   absolute draws, world tips `[N,feet,3]`, ground clearances `[N,feet]`,
   root translations `[N,3]` and rotations `[N,3,3]`. Compare loaded slip,
   support, local steps and root displacement on matching actions. Verify
   timing on the actual transition; readback alone is insufficient.
4. `snapshot(receipt, paired_rows, Path("chosen.json"))` exports held values
   from `[A0,B0,A1,B1,...]` rows with unchanged controls. Bake from the
   original HKX to write ordinary constants without preview bindings.
   Transfer the same values to the generator if it owns the source. Cold
   qualification uses the resulting production assets, never the preview.

`research/live_graph.py` is the development **sandbox** launcher (AE 1.7.104).
Build with `bash HavokLiveEditor/build.sh` when the shared build is free.
From the workspace, run the stock horse trial with an empty data directory:

```bash
source ./native-env.sh
empty=$(mktemp -d)
./skyrim-session.sh python3 -B HavokLiveEditor/research/live_graph.py \
  HorseProject 068D6D:Skyrim.esm --data "$empty" \
  --rest-state RootBehavior:0 --event attackStart_Attack2 --clip Attack2 \
  --revision 1.15 --span 165
rmdir "$empty"
```

For the private development build append `--dll build/havok-live/live-lab/HavokLiveEditor.dll --replay build/havok-live/live-lab/replay/Replay.dll`.
For loose assets use their Data directory, add `--plugin` for each plugin in
load order, and select the actor, event and clip from that project.
The fixed step is 1/60 s. `--span` gives each action time to finish.

* Repeat `--revision` with a **behavior HKX path**, a playback rate (0.5–2),
  or `hit:N`. Each request starts from the original project. The controller
  reads a file only after observing A's action on the original or restored
  graph. `hit:N` measures the single absolute behavior trigger, then changes
  clip playback to reach it at update N, counting the first clip update as 1.
  This also retimes other events. It does not change the distributed files.
* Use one character and one self-contained root. Keep the rig, slot order,
  clip inventory, event names/flags, variables, roles and properties compatible.
  For `--rest`, the two actors must first agree on the complete active clip
  and machine signature across three updates. For independent random layers
  use a verified inner `--rest-state Machine:ID`. Both modes require rest,
  zero speed, no combat, pairing, mount or active transition at replacement.
  The original manager stays live through the initial validation/discard.
* Follow `live.jsonl` in the printed directory. `trace.json` joins HLE frames,
  source indices, receipts, deployments and up to eight named world markers.
  The next update publishes the preceding pose, so each generation lacks
  its final pose. `verified.json` checks observed rates, hit steps, ownership,
  retirement, control continuity and restoration. For other edits inspect the
  affected consumer in the trace; a rate check alone cannot certify an IK fix.
  Replay with `python3 -B HavokLiveEditor/research/live_graph.py --offline <trace.json>`.
  This bounded run records no images. New events, child behavior owners,
  cache edits and final installed-file qualification need separate tests.

### Insert local variables in a live revision

The default requires identical variable tables. For a single-owner behavior,
declare each **new project-local** scalar with `--local name:bool` or
`--local name:real`. Use a project prefix (2–12 lowercase letters followed by
an uppercase letter), at most 63 characters per name, 32 declarations and
256 total variables. Check that the names belong to the author, not the engine.
The new graph may insert them between existing variables. Rebuild the HKX
with its own binding indices. Preserve the relative order, types, roles,
flags and member/sync links of existing variables. Additions must have
zero role and flags. No transfer of old values, references or quad indices.

For example, set these shell variables from the project's inventory and
replace the example local names with the additions in the candidate:

```bash
./skyrim-session.sh python3 -B HavokLiveEditor/research/live_graph.py \
  "$project" "$actor" --data "$data" --plugin "$racePlugin" --plugin "$actorPlugin" \
  --rest "$rest" --event "$event" --clip "$clip" \
  --local labWeight:real --local labFlag:bool \
  --revision "$candidate" --revision probe
```

`--revision probe` selects the named unbound unit-rate clip and requires one
enabled modifier list containing an enabled speed sampler. The list must run
during the trial. The probe adds a BOOL driven by
`Speed` and a REAL initialized to .75, evaluated to 1.25 at rest and bound to
`playbackSpeed`. The clip's unbound value is 1. Check `linkedWords` for both
actors, the measured rate, HitFrame and rollback. Each audit resolves the
current wrapper's variable addresses, getters, cache, channels and events.
This extra telemetry uses the 16,384-signal buffer. A dropped signal fails
the run. See [the measured sequence](../research/README.md#local-variable-insertion-on-17104).

### Run a sandbox exercise between swaps

Mode 20 also accepts an optional native `LiveExercise` callback in a private
lab build. Pass it to `graphtrace::liveUpdate` instead of replaying one input.
The first call has `start=true`; return `running` during the encounter and
cleanup, `complete` after settling or `failed` to abort. The callback runs
on the game task queue. Do not block it or retain actor pointers. Check the
provided FormIDs and generation tokens. A remains the subject and B stays
on the baseline. The controller can append `opponents` to the roster after
the pair. Each new exercise runs after installation or restoration. The
manager still rejects combat, movement, active transitions or a non-rest pose.

For an open series, use the configured round count as a ceiling. Make the
decision after the baseline exercise or a restored replay. Keep the game
responsive while the driver inspects the results. Publish another compatible
manifest and return `complete`, or return `finish` to close the series. `finish` on
a private generation fails. Record the actual published count in the trace.
Export only the verified input bytes; the private names belong to the session.

Use `live_graph.verify_pair` on the trace before evaluating the exercise.
Supply only independently logged subject setup draws as `resets`. A reset
never excuses a control displacement. Check the actual AI target, impacts,
health, contact and return to rest in the exercise's own ledgers. The CLI
without a fixture continues to use the paired input and `verify`.

## Laboratory launcher

Use the development launcher to place a controlled pair, retain a capture
for offline analysis or run the automated checks below.

From `~/Dev/skyrim`, run the interactive inspector exclusively:

```bash
bash HavokLiveEditor/build.sh
./skyrim-session.sh python3 HavokLiveEditor/research/actors.py --project HorseProject --inspect-graph
```

The launcher opens the Actors inspector on the first of two test creatures
in QASmoke. Use **Up/Down** or click a row to compare them. **Enter** opens
the graph, **Backspace** closes it and **End** finishes the capture. A run
also ends at 6,500 collected updates across all actors.

## Project resolution

For mod projects in the research setup, use
`graph_trace.py --project-hkx` with a Data-relative HKX path. Replay reads
`Skyrim - Animations.bsa`, then optional `--bsa` archives in the order
given (last wins), then physical loose HKX under `--data`. The JSON names
the source and SHA256 of each project, character, rig and behavior. `slots`
records character animation order and file availability, not clip validity.
For each clip generator, `details.binding` gives its normalized path,
winning `origin` and all matching character `slots`, including in referenced
graphs. An empty list means no binding by path, multiple entries mean an
ambiguous slot, and a null origin means the file was not found. **Source**
shows these slots; compare them with the active clip's binding, not its
AnimationData key. Replay rejects an observed nonnegative binding outside
the candidate list when there are candidates. Loose slot files are hashed
at indexing and checked again in the sandbox before launch.
Follow `references` by **source path and offset**. Only references reachable
from the root generator are followed. Shared paths are visited once;
missing graph files, multi-character ambiguity and reference cycles fail.

The interactive launcher uses the installed Data directory, stock animation
archive and loose HKX. `--actor-base 023ABE:Skyrim.esm --project WolfProject
--inspect-graph` resolves the NPC and sex-specific RACE path. Extra
`--graph-plugin` names instruct the record reader; they do not activate
plugins or add BSAs. Use a resolved loose profile with a matching merged
cache and active plugins in the test prefix. `debug.manifest` captures the
resolved project; `debug.files` carries the per-file graph indexes. A
reference proves a possible path. Only frames and signals show actual use.

## Follow an attack

1. Choose **Event → HitFrame → Arm trace**. Click **Replay Attack2** on a
   test creature with that input event. The request goes to the actor's
   graph; a state that cannot take the event can ignore it.
2. The trace stops on the first sample after the event. **Variable** stops
   on a changed root word; **Node** stops when the selected authored node
   becomes active. **Hold trace**, **<**, **>** and the slider navigate
   recorded updates for this actor and graph. **Go live** follows the latest
   update again. These controls leave simulation running.
3. **States** shows active machines and clips, including both sides during
   a blend. A state can change before the outgoing clip disappears.
   Hover a row for file, object offset, template (`T`) and clone (`C`).
   Tokens compare addresses within this process only. An address can be
   reused after deactivation.
4. **Signals** shows handler calls, predicate results and transition
   weights newest first. A single event can reach multiple machines.
   Hover an event to see which file owns its ID. Only a change of state
   constitutes direct evidence that this handler changed the machine.
   The signal list stops at the selected post-update observation; advance
   one sample for a weight generated later in that draw.
5. **Variables** highlights differences from the previous update. **Nodes**
   includes modifiers and references. Expand **Source** rows for bindings,
   expression text, references, clip paths and authored edges (`*` means
   wildcard). Offsets are relative to the HKX `__data__` section. Runtime
   blends are allocated separately: use the endpoint template pair in
   Signals to identify the relevant transition.

## Step a live graph clock

For the first horse in a stock `HorseProject` session, click **Hold graph
after HitFrame** before **Replay Attack2**. On the first matching hit during
the supported clip, **Step graph** passes one normal update and **Resume**
restores continuous playback. The hold automatically expires after
120 draws. Changing subjects or closing the panel releases the hold.

This mode uses a fixed 1/60 s simulation step in the disposable profile.
The original graph update still runs with zero elapsed time during a hold.
AI, physics, other actors and external events continue. The gate checks
the spawned reference, graph, active Attack2 clone, binding 1, elapsed time
and absence of an active transition. It releases on a mismatch. Loose
actor HKX or AnimationData overrides disable this experiment.

## Preview a different nested destination

In the stock horse session, select the first spawned horse and **Go live**.
Wait for `RootBehavior` state 0, then choose **Preview Attack2 -> Attack1 once**.
This sends event 129. **Private Attack1** records a one-shot transition choice:
the outer state is still 21, but `Attack1Behavior` enters 0 instead of 1.
Check the `Attack1` clip and binding 0. After return, **Replay Attack2**
should play binding 1 on either horse. [Example](../screenshots/2026-12-24-graph-private.png).

**Cancel private preview** clears a pending request. Switching graphs or
closing the panel also cancels it. Requests expire after 30 draws. A rejected
destination uses the original choice. This experiment reuses two compatible
edges; **Source** shows the unchanged authored HKX. It does not publish an
edited file or load a new behavior graph.

## Reproduce the checks

```bash
python3 HavokLiveEditor/research/graph_trace.py
python3 HavokLiveEditor/research/actors.py --graph-smoke horse --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke bear --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke step --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke lifetime
python3 HavokLiveEditor/research/actors.py --graph-smoke transition --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke branch --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke branch-private --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke reference --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke reference-private --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke replace
python3 HavokLiveEditor/research/actors.py --graph-smoke private --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke stage
python3 HavokLiveEditor/research/actors.py --graph-smoke swap --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke sync --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke blend --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke course --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke angle --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke brake --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke slots --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke slots-stock --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke rebind --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke camera --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke world --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke cross-save --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke mount --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke bear --offline
python3 -m unittest discover -s HavokLiveEditor/research -p 'test_graph_trace.py'
```

`graph_trace.py` builds the offline behavior inventory from `projects.json`.
Use `--offline` with any smoke mode to replay the paired
observations without launching Skyrim. The bear test requests the attack
early, before the idle AI can enter a lay-down state. The horse test
checks the three trace breakpoints. The step test checks both state
clocks and the clip clock, single event receipts, return timing and the
second horse's uninterrupted playback.

The structural tests run in temporary Data:

- `slots` cold-loads a loose `Characters/Horse.hkx` with the first two
  animation names exchanged. `slots-stock` repeats from the archive.
  Keep the matching JSON and JSONL for each. Both horses should run the
  original Attack2 on binding 0, then binding 1 in the stock process.
  The nested state remains 1 in both runs. Check all 80 steps against
  the animation control, including HitFrame at step 34.
- `rebind` changes only the private character's order in `swap`. Expect
  Attack2 bindings 1 → 0 → 1 on A and 1 throughout on B. `camera` switches
  third → first → third person during A's private attack. Check the actual
  camera state at B's input, then again after restoration.
- `world` creates a uniquely named temporary save directory, saves with
  the private character active and loads that same save. Check the SKSE
  message order and the end of the original trace. The private root can
  survive the load. Compare Attack2 bindings before and after the explicit
  idle rebuild (0/1 → 1/1). Only the disposable lab driver does this.
- `cross-save` saves the same pair first on stock, then on the private
  graph. Load the earlier stock save. Check the names at the actual save
  and load calls as well as runtime graph ownership after the load.
- `mount` activates the private horse twice with the player. Match the
  same scene across the horse and both player graphs. In `paired` signals,
  `key` is the graph generation, `clone` identifies the scene, `before`
  is the synchronized binding, `after` the child clip's character slot,
  `phase` its local seconds and `weight` the lead flag. In `mount` signals
  `weight` records the replacement blockers: 1 synchronized node, 2 sync
  flag, 4 mounted interaction, 8 blend, 16 no idle root, 32 invalid read.
  `PairEnd` alone does not permit a swap. Check the synchronized tail,
  the mounted idle and the unrelated horse before accepting restoration.
  `Paired_Mount.hkx` and `Paired_Dismount.hkx` each target a combined
  `PairedRoot` skeleton. A child slot selects a file, not one actor's
  bone range. See the [archive check](../research/README.md#combined-mount-rig-ae-17104).
- `lifetime` refreshes the first horse, then disables and re-enables it.
  Both horses replay Attack2 before and after the cycle. Deactivation
  ends the old trace. Select the new row to inspect the new generation.
- `transition` cold-loads a new `HLE_Attack2` event and edge on the first
  horse's **shared project**. The first horse receives the new event and
  its peer receives the stock attack. Both must enter nested state 1.
- `branch` adds nested state 2 and a modifier over the existing Attack2
  child. The new input enters 2 on A; #129 still enters 1 on B. Match
  the single probe receipt to A's HitFrame at +34, then follow the
  outgoing nodes through the 0.20 s blend. Keep both JSON and JSONL.
- `branch-private` uses the same branch on a new private path with
  unchanged symbols. Require 177 → 179 → 177 static nodes on A and
  177 throughout on B. The middle attack alone should emit the probe.
  `cannedTurnStrafeLeft90` is a test tag, not a turn command here.
- `reference` moves that branch into `Behaviors/HLEProbe.hkx`. Its local
  #0 must reach the root as #46. `reference-private` repeats the test
  across discard, install and rollback. Require a second loader lookup,
  separate child maps and 182 static nodes on the installed graph. Check
  child deactivation and subsequent map release, not just the root swap.
- `replace` starts with a loose copy of the archived behavior. While
  the first horse is disabled it replaces that file with the same
  candidate used in `transition` and checks the rebuilt graph. On
  1.7.104 with the peer active, the engine reuses the stock template.
  The new edge is available only in the cold-load test.
- `private` requests nested 0, then an invalid destination. It checks
  Attack1 followed by stock Attack2 on the same graph, two stock peer
  attacks, clip times, receipts and uninterrupted updates.
- `stage` loads a separate project, character and behavior with the
  original symbols. It verifies independent linking and intentionally
  discards the candidate before attachment. Both original graphs must
  continue, and the temporary clone, wrapper and source must retire.
- `swap` repeats the discard, then rebuilds the first horse's manager
  with the separate behavior and finally with stock. Each request waits
  up to 40 extra draws for state 0 without an active blend. The test
  follows the subject across generations. In the [middle attack](../screenshots/2026-12-24-graph-swap.png),
  check the `hle01behavior.hkx` path and `IdleChairSitting` #132 → 21.
  The first and last attacks use #129 on stock. The peer must keep
  its original graph, template and symbol maps throughout. This is a
  fixed test fixture; it restarts at idle and does not migrate a running clip.
- `sync` adds the [engine checks](#engine-links) to `swap`. Replay with
  `python3 HavokLiveEditor/research/actors.py --graph-smoke sync --offline`.
- `blend` repeats `sync` with [attackStart_Attack2 #129](../screenshots/2026-12-25-graph-blend.png)
  for all six attacks.
  Compare the middle attack on A: `swap` uses #132 at 0.10 s, `sync` uses
  #132 at 0.20 s, and `blend` uses #129 at 0.20 s. Replay each with
  `--offline`. The reported lag counts draws from the first positive `Speed`
  to `iSyncIdleLocomotion` becoming 1. Check `HitFrame` separately against
  the clip clock. `baseline` is the last idle draw before the root changes
  state, determined by capture order on that graph. A notification can
  precede or follow the graph update in the same draw. Count `HitFrame`
  from that baseline (+34 steps), not from the debugger stop.
- `course` rebuilds A at rest without transferring variables, then sends
  A and B toward separate targets 90 draws apart. It compares seven channel
  audits per horse with the corresponding graph frames, the SpeedData
  request and return, and the next forward blend input. `lag` is the first
  positive `iSyncIdleLocomotion` draw minus the first positive `Speed` draw.
  `travel` sums horizontal distances only between adjacent active locomotion
  frames. Keep both `graph-course.json` and `graph-course.jsonl` for replay.
  The paths have different lengths; do not use their totals as a speed ratio.
- `brake` repeats the diagonal request with both horses starting at the same
  measured XY. The control is repositioned before its path request. On the
  first non-forward sample queue a game-thread read of channel 207557 and
  the holder's REAL `Direction`. Compare to the last published graph word
  before the read and check the blend on the following update.
- `angle` places each target diagonally ahead just before requesting the path.
  Keep `graph-angle.json` and `graph-angle.jsonl`. Compare the debugger's
  `startXY` and `targetXY` with the actual `deltaXY` from active steps.
  `worldDegrees` is measured from world +Y toward +X. `directionRange`
  uses the graph's normalized turns, checked against each sampler query.
  `offAxis` counts active samples more than 0.001 turn from forward.
  `offAxisBlends` counts how many of those samples the next forward blend
  consumed. Replay requires at least one on the private graph and reports
  whether both horses supplied one. A diagonal path or a nonzero `TurnDelta`
  alone does not count.

Output: `build/havok-live/graph-<mode>.json` for the tests,
`graph-<project>.json` for interactive sessions. `debug.files` records
the exact behavior hashes and symbols. `debug.frames[].seq` joins to
the animation frames and received tags. `order` interleaves graph frames
with `debug.signals` within the process. Signals use file-local IDs,
so join them by owner and symbol, never ID alone. `debug.lifetime`
contains WineDbg identity tokens local to that list. These use a
different numbering scheme from the UI's graph and node tokens.
`--inspect-graph
--project HorseProject --offline` summarizes the last interactive capture.

## Engine links

Run `python3 HavokLiveEditor/research/graph_sync.py` after `graph_trace.py`
with Python Capstone installed. `build/havok-live/graph-symbols.json` indexes
the stock archive by behavior path and local ID. `projects` lists the
projects whose character-rooted reference traversal reaches that file. Check actual owners
before editing a shared file. `fixedStrings` records short recognizable
access sequences in the verified PE. A literal alone (`literalRVAs`) does
not prove an engine read or write. `channel` is a possible polling channel;
`syncMachines` lists authored sync-mode start states. These are distinct
from ordinary `startStateId` bindings and from event flag 2 (sync point).
Flag 1 means silent. `actorResponse` and `playerOverride` describe outgoing
response routes, not evidence that a handler ran. `triggers` lists authored
behavior triggers; animation annotations appear separately in live frames.

### Which names can I change?

Skyrim looks up some graph variables by **name**. The word number in the
HKX is local. For example, `bIsSynced` is BOOL #36 on Horse and #39 on
Bear. `FixedStrings +0x578` is the location of the engine's string, not
the graph word. The two horse `IsActive` modifiers write the graph value;
Skyrim reads it. Preserve the name, type and meaning on any replacement
that participates in that interaction.

On AE 1.7.104 `iSyncIdleLocomotion`, `iSyncTurnState`, `iSyncForwardState`,
`iSyncStrafeState`, `iSyncSprintState`, `bIsSynced` and `bSpeedSynced`
are fixed strings with engine call sites. A given project need not declare
all of them. `iSyncTurnDirection` in Horse is **not** `iSyncTurnState`.
The prefix alone says nothing about engine ownership. `Speed`, `Direction`
and `TurnDelta` are also looked up for actor channels.

`blendFast` is an example of a graph parameter bound to transition durations.
No exact PE literal was found for it. To rename an internal parameter,
check all referenced graphs, expressions, bindings, scripts and plugins.
Preserve the local index or remap every indexed reference. To use a custom
name behind an engine input, keep the engine-facing variable and derive
the local value from it. For an output, publish the result to the original
name. Avoid two writers for the same value.

In horse `sync` and `blend` captures, filter `debug.signals` by actor and draw.
`variableLink` resolves each name to the current clone's word, `actorRead`
compares the word to the typed holder getter and `vectorRead` checks the
three exposed components of `TargetLocation`. `channelLink` checks each
bound channel's type table and current value. Compare `cacheLink` before
the getter sweep with `cacheAfter` afterwards. The sweep itself fills the
cache. A key of −1 means the name has no slot on this horse; −2 means a
pointer outside the active value set and fails the check. `eventLink`
checks both name → ID and ID → name. Compare `inputID` in `debug.lifetime`
with the state-machine dispatch and join outgoing `tags` by actor and
sequence. Multiple machines can see a single event. The measured entry
blend changes; the attack clip and its trigger times stay on the same clock.
