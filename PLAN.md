# Havok Live Editor — working plan

**2027-01-01 · [Graph RNG and offline replay](research/README.md#graph-rng-on-17104).**
Stream the original RNG seed and current word at the update boundary.
HKSK matched both the linked bear and a complete random horse run,
including the tail shared across a headshake fade. Next: distinguish
external notifications from pumped events directly at the caller.

**2027-01-01 · [Bidirectional graph stream](research/README.md#graph-stream-on-17104).**
The sandbox streams ordered frames and signals and accepts targeted root
events and clock commands. Bear A/B passed including a linked attack and
single update. The Tk timeline followed a horse pair with a second socket
client driving the graph. Next: compare nested selection against HKSK.

**2026-12-30 · [Profiled numerical tuning](research/README.md#profiled-numerical-tuning-on-17104).**
Replay can instrument expression literals, transition durations and direct
blend weights, then bake a held revision from the source HKX. The Hoarvor
lab measured two braking reversals after live edits. Next: isolate the
duration consumer with identical incoming poses and test a direct layer
weight on a visible, unmasked child.

**2026-12-30 · [Tiled Linux labs](research/README.md#tiled-linux-labs-on-17104).**
Two simultaneous borderless games verified in the top row, then a pinned
bottom-right window. Automatic probes use a compact status line. Next:
exercise the focused panel toggle and a full four-game grid.

**2026-12-30 · [Named Linux labs](research/README.md#named-linux-labs-on-17104).**
Concurrent two-prefix SKSE loader and controller check passed. Sequential
game runs validated graph swaps in one slot and direct inputs in another.
Two simultaneous games passed the same checks over 33.83 s of shared
play. Use graph steps for timing; keep frame pacing tests exclusive.
Next: compare sustained load on two contact-heavy scenes.

**2026-12-30 · [Direct inputs](research/README.md#direct-inputs-on-17104).**
Prefer a bounded actor-local feedback loop for numerical tuning across
activities. Validate each exercise's own sensor and response. Use a
quiescent swap when the graph structure changes.

**2026-12-30 · [Open AI exercises](research/README.md#open-ai-exercises-on-17104).**
Mode 20: three edits, three restores, seven encounters and a baseline
`finish` in one game. Preserve rendering during decisions. Next: use
actor-local REAL inputs for continuous tuning inside an encounter.

**2026-12-30 · [Local variable insertion](research/README.md#local-variable-insertion-on-17104).**
Mode 20 accepts declared BOOL/REAL additions. One launch, `live-graph-o3e24dsm`:
109 → 112 → 109 → 111 → 109 links on A, 109 throughout on B. Bound playback
advanced contact from step 29 to 24 and restored 29. Replay now locates
the probe host by its enabled speed sampler and uses the caller's clip.

**2026-12-30 · [Live creature revisions](research/README.md#live-creature-revisions-on-17104).**
Mode 20, `research/live_graph.py`: stage compatible single-owner behaviors
after a live measurement, discard, install, exercise and restore A with B
running. Passed on a loose project and stock Horse. Loose project trace
`live-graph-ggihn981`: external file, then measured 29 → requested 35 → 29
HitFrame steps, eight world markers, no DDS. Next: use the same protocol
between AI encounters, recheck control and rest after disarm, join floor
rays to the final skinned pose. Retain cold-load and visual release checks.

[Manuale operativo in italiano](docs/manuale.md) · [English user manual](docs/manual.md)

**Distribution · 2026-12-25.** [0.2.0](README.md) links the asset code into the SKSE
DLL with NativeAOT. Start with F10, select an actor, then F6 to open its tools.
Switching tools retires the previous capture after callbacks and file work finish.
The [archive check](research/README.md#in-process-editor) covers each writer and
reverse restore. A disposable game verified live spline export, two-actor
isolation, F8 undo, switching from Live HKX to AnimationData, reopening after
End, cold loading of the shared file and journal restore.

**Post-0.2.0 · [load-game invalidation](research/README.md#changing-saves-during-live-hkx).**
The two-horse test under WineDbg reproduced a stale F6 picker if a save was
loaded before its catalog was ready. SKSE now blocks preview callbacks at
PreLoadGame and the renderer cancels pending switches before reopening.
Both loads passed with the fix: during Attack2 revision 1 and during catalog
startup. The same references returned to stock poses after F10 → F6.
The standard Release DLL restored MOVT on load and accepted a new preview.
[Switching camera views](research/README.md#switching-camera-views-during-live-hkx)
also passed under WineDbg: first → third → first kept the +7 Z preview on
the selected horse through both replays. F8 restored the original pose.
Next: repeat load on native Windows across two different saves.

**Primary goal: fine-tune creature projects in a running Skyrim session.**
Select an actor to identify its project, see which movement source
the engine actually uses, edit it, compare with the baseline on the same gait,
revert, then save the changed entries back to SpeedData and replay. The project is the persistent authoring target;
actors are temporary test subjects. Human and player trials are regression controls.
The three gameplay caches are first-class editable assets. Graph visualization
and animation reload must eventually work with them in the same session.

**Status:** stage 0 mapping continues; stages 1–2 have a working [speed probe](research/README.md#gameplay-probes).
On 1.7.104 a Debug SKSE plugin captured gameplay, previewed a single curve
point for one NPC, preserved bystanders and reverted it. A fresh game loaded
the same edit as a shared loose file. [Motion probes](research/README.md#motion-and-movement-sources)
confirmed a next-update change to the generated forward walk blend, read the
live MOVT speeds and reproduced an animation-driven chair exit from animdata.
The [controlled player walk](research/README.md#controlled-player-walk) showed the edit
slowed the clip clock 28.75% while world speed stayed at 47.85 units/s. The
low-foot drift estimate rose and undo restored playback. The [live ImGui
inspector](docs/locomotion-inspector.md) and free-running A/B/undo now work
at two speeds. The [all-project probe](research/README.md#all-project-engine-checks)
matched the game on all 49 stock animation set projects: speed lookup,
translation and rotation. [Live coverage](docs/creature-measurements.md):
49 graphs by project, 41 with positive speed requests, 38 with identified
sampler-fed ladders. [Actors](docs/locomotion-inspector.md#select-an-actor-and-tune-movement)
now opens the inspector on the selected graph. The HLE7 probe supports
graph-local SpeedData X edits, clip speed references on sampler-free graphs
and eight independently adjustable actor-local MOVT-derived limits. The
[provider trace](research/README.md#actor-selection-and-live-movement-limits)
distinguishes a staged edit, actual controller read and measured world travel.
The [49-project gallery](screenshots/2026-12-24-actor-controls/README.md)
shows the independent forward-walk edit and controller return for every project.
HLE8 adds [graphical SpeedData editing](#stage-2-graphical-speeddata-editing)
and direct X-field replacement. The two-horse test passed through a fresh process.
The [moving horse trial](research/README.md#moving-horse-verification) verified
the graph write, active trot blend and clip clock. Across two pairs, point 12
X 275.5 → 270 slowed playback 1.30% at nearly unchanged world speed. Estimated
hoof drift was sensitive to the height cutoff.

HLE9 adds the [creature stance survey](research/README.md#creature-stance-survey):
35 ground rigs, 118 live markers, 87 stable forward loops on 29 projects.
The [coverage table](docs/creature-stance.md) accounts for all 46 creatures
and three control graphs. The inspector shows per-limb phases and offers
48 model previews on 11 projects. Two DogProject comparisons reduced
estimated stance slip at matched speed. The horse trot aligned with the
live trajectory but the old point-12 experiment is not a recommended fit.
**Stage 3 — AnimationData verified.** [Two-horse Attack2](research/README.md#animationdata-editor--first-movement-replay)
verified actor-local travel scaling, undo and shared cold-load in disposable Data.
The [AnimationData inspector](docs/animation-data.md) shows loaded behavior
triggers, clone triggers, bound annotations and actor events. Changing only
cached HitFrame to 0.9 s left the horse annotation at 0.566667 s and actor
receipt near 0.574 s. [HLEC synchronized saves](research/README.md#synchronized-event-saves)
now update the owning animation annotation or behavior trigger and the
matching cache occurrences by default. After restart both horses received
HitFrame at 0.901 s and returnToDefault at 1.173 s (targets 0.900 and 1.160).
Source-only and cache-only modes are explicit. Multiple compatible owners in
one project are listed and saved together; unresolved and cross-project
sources are blocked. Six-owner WalkForward synchronization verified offline.
Duration, playback, translation components and yaw are cache edits only.
[HLEE travel comparison](research/README.md#animationdata-agent-and-world-travel)
plots the animation agent's XY request and measured actor positions in the
initial heading frame. BearProject `AttackLeft1` and its mirror share key 4.
Actor-local preview: 74.73 vs 99.63 units requested. After save and restart:
74.72 on both, preview off. Both variants passed independent cache replay.
The [inspector](docs/animation-data.md#comparing-predicted-and-measured-travel)
also shows distance over time and endpoint gap. Controller comparison uses
the existing horse trot traces.

**Stage 4 — AnimationSetData inspector and MovingAttack editing.** [Consumer map](research/animation-sets.md)
and [five two-horse probes](research/README.md#animationsetdata-consumers)
on HLEE. 273 AE IDs, 47 RTTI tables and 49 dispatch slots checked. A
second set can remove both race attacks even though Attack2 still plays.
With explicit 0/0 ranges and a separate unconditional Draw set, race
attacks point to set 1 and the graph preloads from set 2.

[AI combat trial](research/README.md#ai-melee-prediction): 277 AE IDs,
48 RTTI tables, 51 slots. EncHorseGrey attacking EncDeer reached 49171
and sent attacks without graph replay. Editing the cached HitFrame in
memory left the current prediction stale. Resetting either cached hand
key or array alone also left it stale. Resetting both or entering a new
context resampled the hit at .9 s instead of .566667 s, changing Attack2
travel reach from 126.81 to 113.58. These were debugger controls.
With a cold cache-only edit the AI accepted .9 s but the actor received
HitFrame at .5725 s. Changing only the SetData `MovingAttack` flag
selected the attacker-speed path in all five Attack2 checks.

The [read-only inspector](docs/animation-sets.md) now distinguishes disk
and loaded indices, queue and graph inputs (including failed reads),
fallback, race owner, observed binding ID and HitFrame receipt. It compares
file travel with derived reach and live cached time with AI time, marking
pending refresh, observed resampling or reuse. [HLEE + SET2 evidence](research/README.md#creature-set-inspector):
46 creature manifests staged offline, six horse fixtures live, 80 matching
selector results, direct split-file save, fresh load and rollback in
temporary Data. SphereCenturion confirmed 9 disk vs 8 loaded, hands 7/7
without an owner and later 0/0 with `Sphere_1HMCombat.txt`. The final
build matched WineDbg on all six refresh observations, including the
unresolved mapping control, resampling at draw 421 and reuse at 572.

[HLEF MovingAttack](research/README.md#movingattack-editor) verified on
1.7.104 (DLL `b46a9809…`, Replay `c1607d29…`). The [editor](docs/animation-sets.md#preview-and-save-movingattack)
waits for the AI to sample the selected attack before enabling the shared
save. Horse Attack2: 126.81 → attacker speed → 126.81 → attacker speed
in one context. A second horse on the same array kept 126.81 throughout.
In disposable Data the save changed one digit, cold load reproduced it
with preview off, and rollback removed the first loose file. The initial
two-pair run missed the final binding at shutdown; synchronized publication
matched 480/480 edit and 161/161 cold frames. Other set fields are read-only.

**Stage 5 prototype — [HorseProject Idle pose reload](docs/idle-reload.md) verified.**
The [cache trace](research/README.md#horse-idle-hkx-reload) found one
shared spline across 731 samples, even after replacing the loose file
and reactivating Idle. HLEH (DLL `95648e63…`, Replay `334646f7…`) uses
the interleaved sampler for the selected horse at the existing clip time.
Five changes including two rollbacks reached the scene and a completed
Present in 56.8–65.0 ms with Idle active. All 97 edited samples matched
offline replay. A truncated file preserved the last valid pose; the
control retained the original. A separate cold load used the new HKX
on both horses. This is a fixed-template pose override, not eviction
of the shared resource. An inactive Idle can delay the visible result.

**Stage 5 complete — [creature reload in Actors](docs/idle-reload.md#actors-panel).**
HLEI (`d1392d54…`, Replay `c531f37a…`), 290 AE IDs, 52 RTTI tables,
58 slots. [Seven phases on both pairs](research/README.md#creature-hkx-reload)
verified same-path replacement, malformed input, two restores and control
isolation. With Idle active, rename to scene + Present took 62.3–67.5 ms
on DeerProject (42 tracks, binding 8) and 61.5–65.3 ms on HorseProject
(39 or 53 tracks, binding 4). The binding is resolved from the character,
independently of the movement key. A/B and shared HKX-only save are explicit.
Offline, the launcher decoded at least one clip from 46/46 creature
projects. Both Draugr projects required preview-only shared paths.
In separate live/cold pairs, a +12 deer pose, a half-duration loop and
an 8 units/s extracted Y reference frame reached the selected actor,
then both actors after restart. Each test rolled back the first loose
copy. Extracted motion is measured at the clone, independently of travel.
Horse Attack2 HitFrame moved from .5667 to .9167 s on the target
only, then .9167 s on both after a cold HKX-only load (authored .9 s,
cache .566667 s). Eight validation and persistence tests passed.

**Stage 6 complete — [graph debugger](docs/graph-debugger.md).**
HLEJ adds a read-only behavior index and [graph telemetry](research/README.md#behavior-graph-trace)
(307 AE IDs, 57 RTTI tables, 62 slots).
Horse pair passed: the observed 0 → 21 → 0 path used nested state
1 and .1/.2 s bound durations. Both bears verified `QuadrupedBFR`,
event 49 → 63, ordinary vs mirrored predicates, binding 3 and a
return from state 22. A bounded first-horse graph hold at 58329
stopped both state clocks and Attack2, passed one tick and resumed.
DLL `c7405360…` passed all three live and offline trials. Node,
variable and event breakpoints hold the trace. The real clock gate
is restricted to the first stock horse's stable Attack2 after HitFrame.
Replay `2529ae1d…` indexed 79 behavior files for 46/46 projects.

**Stage 7 — [graph lifetime and structural edits](research/README.md#graph-lifetime-and-structural-edits), stock HorseProject.**
HorseProject, DLL `af16544b…`: a 3D refresh retained the manager
and graph. Disabling the spawned actor detached the manager before
destruction. Re-enabling recreated the process, manager, wrapper,
graph and values but reused the peer's template. First replay lost
received tags after recreation: the event join still saw the old track.
DLL `eb826d61…`, Replay `1ac6cdd4…`: deactivation now retires
the graph token and its event track. All four attacks passed, including
receipts on the recreated graph. A new `HLE_Attack2` event (141) and
edge to nested state 1 worked on cold load alongside original input
129. Replacing the same loose HKX during unload did **not** reload
the behavior: the rebuilt manager took the already linked project
path and cloned the stock template. 330 IDs, 58 RTTI tables, 71 slots.

63844 → 63948 → loader 63873 returns an already linked source. The
cloned graph retains both symbol maps and 177 static nodes. DLL
`d1cd0604…`, Replay `1ac6cdd4…`: [one-shot private transition](docs/graph-debugger.md#preview-a-different-nested-destination)
passed live on the first stock horse. Input 129 selected Attack1 once
through a private candidate at 59382. Invalid target fell back to
Attack2. The same two graphs continued, with both peer attacks stock.
334 IDs, 58 RTTI tables, 71 slots; 15 graph tests, seven offline modes.

`--graph-smoke stage`: 63873 retains resource handles; 63872 can move
dependencies into the project. Separate project, character and behavior
paths forced a new link with 141 events, 76 variables, independent maps
and 177 static nodes. DLL `d50d5066…` faulted deactivating an unstarted
graph. DLL `1fb3113a…`, Replay `6a0eabe5…`: clearing both references
before rejection passed. WineDbg observed delayed source destruction;
both horses kept their graphs and completed both attacks. 353 IDs,
58 RTTI tables, 78 slots.

**[Live isolated swap and restore](screenshots/2026-12-24-graph-swap.png) passed.**
The first swap probe exhausted its stop budget. A 16-draw retry missed
a 29-draw idle blend. A subsequent swap succeeded but `HorseIdle` fired
again on return and looped the attack. Final DLL `df290c2c…`, Replay
`08b08fd3…`: wait up to 40 extra draws for idle and use existing input
132 `IdleChairSitting` only in the separate behavior. `stage` and `swap`
passed live. Rebuilding the manager sufficed without unloading the actor
or replacing its model. G17 → G19 → G20; peer G18 uninterrupted. Six
attacks with correct receipts. 358 IDs, 58 RTTI tables, 78 slots;
27 graph tests and nine offline modes.

**[Engine links and typed migration](docs/graph-debugger.md#engine-links).**
`graph_sync.py` indexes 46 creature projects, 79 distinct behaviors,
3,835 variables, 303 character properties and 9,428 event declarations.
Check folded-name collisions (including unused folder assets), type variants,
actor channels, response handlers and sync-mode state IDs before
transferring any state. Only `blendFast` is opted in. DLL `dce9119b…`,
Replay `59cb12a0…`: one pose worker fault before the first rebuild,
then a successful same-build retry. The private entry blend doubled from
0.10 to 0.20 s, returned to 0.10 s on restore, and stayed at 0.10 s on
the peer. All 450 scalar reads agreed. `bInJumpState` is cached on demand.
Full `sync` DLL `071013c7…`: after one timeout and another worker fault,
selective input breakpoints passed. All six audits matched, including
`TargetLocation` XYZ and both directions of all 141 event links.
39 graph tests. Workspace procedure: `.opencode/skills/skyrim-havok-runtime/SKILL.md`.

Offline `sync` follow-up: during Attack2, A's `iSyncIdleLocomotion`
onset trails nonzero `Speed` by 1/3/1 draws (stock/private/restored);
B stays at one draw. All six entry audits precede nonzero speed.
**Project resolution for mods.** Resolve by asset path, not species or
folder membership. Replay walks project → character → rig, slots and
root → referenced graphs. The new [project index](docs/graph-debugger.md#project-resolution)
reaches 75 files across 46 stock projects; it supersedes the folder
inventory for ownership. In particular Wolf uses `Behaviors Wolf`, not
the `Behaviors` copy with the #28/#54 collision. An explicit NPC FormKey
and ordered plugins can supply an inspector pair independently of the
stock candidate list. Keep the horse constants in the regression fixtures.
General structural edits need resolved identities for each dependency,
compatible bindings and a verified quiescence/retirement contract, not
one branch per species.

**[Character bindings](research/README.md#character-rooted-graph-resolution-ae-17104-2026-12-25).**
All 4,299 indexed clip generators matched one available character slot.
The inspector shows candidate slots and file origin. Replay cross-checks
observed bindings, including clips in referenced graphs. The first
[course](research/README.md#locomotion-after-isolated-graph-replacement-ae-17104-2026-12-25)
failed on A: turn only, no positive speed. Staggered starts timed out on
software Vulkan, then passed on default Vulkan. DLL `cc97d207…`, Replay
`94a8972c…`: A G17 → G21 → G22, B G18. Fourteen audits, 597 forward blend
checks, 468.83/504.40 units of travel. Both selectors rose on the first
positive speed draw. No variable transfer. 51 tests, eleven offline modes.

**[Attack input versus entry blend](research/README.md#attack-input-versus-entry-blend-ae-17104-2026-12-25).**
`--graph-smoke blend` keeps #129 for all six attacks. DLL `51a7ae19…`:
FF000815 G17 → G19 → G20, FF000819 G18. A's selector still lagged
Speed by 1/3/1 draws and B's by 1/1/1. The first replay miscounted
an attack when dispatch preceded the update on the same draw. Counting
from the last idle frame by capture order kept HitFrame at +34 steps
and return at +80. All six audits and the restore passed. Same-build
`sync` (#132, .20 s) reproduced the delay; `swap` (#132, .10 s) did not.
HitFrame stayed at .566667 s in all 18 attacks.

**[Angled course](research/README.md#angled-course-and-actor-direction-ae-17104-2026-12-25).**
The first spawn-only attempt missed a moving audit. Placing the two
targets at request time gave real diagonal travel on both horses
(DLL `70f7296c…`, Replay `f3ea4aaf…`). A G17 → G21 → G22 consumed eight
`Direction=.5` samples during braking; B G18 turned but stayed at zero.
All 14 periodic audits missed the brief nonzero interval. 623 blend checks,
90 tests and 13 offline modes passed.

**[Character slot order](research/README.md#character-slot-order-in-game-ae-17104-2026-12-25).**
Cold `slots` and `slots-stock`, DLL `70f7296c…`: exchanging the first
two animation names in the loose horse character moved Attack2 to 0
on both horses. Removing the loose character restored 1 on both.
All 320 attack steps matched the live control; HitFrame stayed at +34.

Live `rebind` kept B at 1 and A at 1/0/1. `camera` DLL `de10cefb…`
retained that sequence across third → first → third in A's middle attack.
The first `world` run (`c3dedb78…`) found A still private after loading
a save made while attached, despite SKSE correctly closing the capture.
[Explicit recovery](research/README.md#loading-a-save-with-a-private-graph-ae-17104-2026-12-25)
passed with `284ff13d…`. The same-process load still played Attack2 on
0/1. Reacquiring A at rest and rebuilding stock restored 1/1; B kept its
manager. [Synchronized mount/dismount](research/README.md#synchronized-mount-and-dismount-ae-17104-2026-12-25)
passed on `c3a88635…`. The two rider graphs shared the scene with A.
The guard blocked paired playback and mounted idle. Both actions kept
the horse synchronized for 11 updates after `PairEnd`. B kept G18.
[Engine-facing names](research/README.md#engine-facing-graph-names-ae-17104-2026-12-25):
the `mount` repeat stopped inside Skyrim's BOOL read of `bIsSynced` on
the private horse. Name fixed, local index variable across projects.
433 AE IDs, 72 RTTI tables, 95 dispatch slots.
[Stock name cross-check](research/README.md#creature-name-cross-check-ae-17104-2026-12-25):
46 creature projects and three controls, 93 handler classes matched;
107 research tests passed. Keep configurable response keys separate
from native call sites and names supplied by records.
[Paired asset check](research/README.md#combined-mount-rig-ae-17104):
mount and dismount each target 159 combined tracks from two actor roles.
Keep this separate from single-rig edits.

[Cold nested branch](research/README.md#nested-attack-probe-ae-17104):
state 2 on A ran the event modifier at HitFrame, B stayed on state 1.
The branch remains active in the outgoing blend for 11 more samples.
`branch-private` DLL `fb3f38b3…` passed: A 177 → 179 → 177 static
nodes, B uninterrupted, 480 live Attack2 control samples checked.
[New referenced behavior](research/README.md#referenced-attack-probe-ae-17104):
cold and private playback translated child #0 to root #46. Private
G19 had 182 static nodes. Child maps released after discard and restore.
**Actor-first Behavior:** the NativeAOT archive check passed 16 stages
with `e7b4b6d7…` including three action layouts, reference collision,
reopening a two-file graph and rollback. Graph replay: 84 tests passed
after sharing the character-rooted traversal with the DLL.
[In-game test](research/README.md#in-process-behavior-tool-ae-17104):
one-shot private Attack1, shared referenced action authoring, cold
playback on both horses (#141 → #25 → #142), restore and F10 passed
with input fixture `0d079cfb…`. Release link `78bb3edd…`.
**Try branch once** (`4c2a0671…`) restored FF000808 three times in
one session after a referenced branch, an inline branch and a transition.
The first run lost the selected row on return; follow the actor after
retiring its graph. The receipt repeat on `fe1b3db6…` passed all three
branches including the no-marker control. [Earlier stock save](research/README.md#returning-to-an-earlier-stock-save-ae-17104):
`835079dc…` retained the private clone even when the loaded save predated
its creation. A quiet rebuild restored slots 0/1 → 1/1. The in-process
fixture `6cb44461…` restored the referenced branch after loading the
earlier save and on F6, End and F10 during playback. Actor unload
`f734109a…` retired the private identity and a subsequent preview passed.
After five failed routes, [braking](research/README.md#triggered-direction-reads-ae-17104)
passed with `ea13a49b…`: identical placement and targets, .5 on
the graph, manager channel and actor getter at 599/656, 14/13
non-forward inputs consumed. [F10 during mount](research/README.md#closing-during-mount-ae-17104)
passed with `af11d2e9…`. The same four files and clone survived mount,
mounted idle and dismount. Only the quiet graph was replaced.
This closes the stock-horse trial for three layouts. General authoring,
mid-scene changes and recovery from an unconfirmed attachment remain
outside the verified set. Track the intermittent pose fault. Keep
disable/enable confined to lifetime tests.

**Stage 8 complete — [calibration and Blender](research/README.md#calibration-and-pose-exchange-ae-17104).**
Two DogProject cold sweeps reproduced the improvement at 55.46 u/s.
Middle-cutoff prediction errors after save: −0.063 and −0.039 u/s.
Preview requires the original graph, point, revision and no hand edit.
The duration-aware fixture preserved X=72, undid to 71.5, previewed
71.2 and undid again before saving. Cold residual +.0541 u/s.
Scrub the recorded limb segments, contact estimates and IK state.
Blender 5.2.5 → Live HKX → Horse_COM +7 → F8 passed on two horses.
NativeAOT `812c492d…`, Release `607a0bc3…`.

**Stage 9 complete — [IDLE](research/README.md#winning-idle-records-and-normal-playback-ae-17104).**
F6 → IDLE resolves records from Skyrim’s loaded winners. Fixed-roll
selection and draft revert are local; the ESP takes effect at restart.
The failing horse fixture gave 0/451 pawing choices. With the new winner,
draw 1320 selected HorseIdlePawing, dispatched #123, entered state 7 and
played slot 13. The final replay showed 455 failed checks before export,
then playback on draw 1323 despite a set miss. Immediate restore removed
the ESP. On restart Skyrim locked the disabled ESP; hiding it before
launch allowed journal recovery. 24 archive stages, 118 tests and 444
AE IDs verified. This closes the planned acceptance trials on WineDbg.
Next platform check: native Windows profile and save switching.

Deferred calibration: resolve mixed-clip transitions, heading switching near zero and
missing contact windows before extending the fitter to additional points.
Repeat discontinuous travel
in suitable spaces and verify save/load invalidation. Keep graph
tokens session-local.
Update this plan and the evidence log at each milestone, including failed probes,
actual build tested, and the next reproducible step. A symbol in a header is a lead;
a decompile is static evidence; only a measured game run verifies runtime behavior.

## What the editor does

1. Pick a creature project, actor, graph, gait and capture interval. Support both
   starting from an existing Actors row and choosing a project from the full
   inventory to place two matching test subjects in a suitable sandbox cell.
   Show why a clip was selected, the binding actually played, and its movement source.
2. Tune in-game or save from Blender/an external editor. Preview changes without
   restarting, rebuilding the entire installation, or touching original assets.
3. Keep **original**, **edited**, and **effective** values distinct. Show revision,
   owner, query hit/miss, last use, and why an edit is pending or overridden.
   Offer undo/redo, A/B, reset and explicit **Save to SpeedData** on the active cache.
4. Prefer actor-local preview. Show shared project scope explicitly if a consumer
   cannot distinguish actors; disable isolated edits there until resolved.
5. Record a trace that can reproduce an observation in HKSK offline. Long term:
   sweep states, speeds and directions, measure displacement and foot slip, propose
   a fitted curve, preview it and commit only selected changes.

## Implementation order and acceptance gates

| Stage | Work | Evidence required to advance |
|---|---|---|
| 0. Map runtime | Port HKSK findings to 1.7.104. Trace speed query first, then movement, sets, combat and resource lifetime. Probe graph reconstruction early. | Versioned address ledger, raw instruction and Ghidra checks, live breakpoints and explicit gaps. |
| 1. Observe | C++23 SKSE plugin, CommonLibSSE-NG, dockable Dear ImGui/DX11, actor selection, telemetry. Start the HKSK helper in parallel with this work. | Real gameplay trace: actor, graph, project, state, direction, goal and sampled blend input. Show unknown fields as unknown. |
| 2. Speed | Read the three cache models; implement the speed curve editor and reversible query overlay first. | Change one point, see a matching lookup, measure motion separately, A/B with a second actor, undo, replace the selected SpeedData entry, reload and reproduce. |
| 3. Animation data | Edit event times, playback scale, duration, translation and rotation keys. Draw predicted trajectory vs actual displacement. | Replay an animation-driven clip and verify travel and event timing; compare with controller-driven movement. Verify other clips sharing a movement block. |
| 4. Set data | Inspect swap events, hand ranges, preload checksums, attacks and clip lists. Preview and save one moving flag. | Replay an attack; observe matching set, predicted reach, hit time and actual event. Verify refresh, actor isolation, undo, shared cold load and rollback. |
| 5. Animation reload | Watch loose HKX; validate skeleton/tracks and annotations, stage a new resource, rebind, restart or preserve normalized time. | Same-path replacement of an already cached third-person idle, including rollback, malformed input, repeated reloads and unchanged bystander. Target <250 ms from completed write to visible change; measure it. |
| 6. Graph debugger | Map live clones to authored templates across files. Inspect variables, events, expressions, blend weights, states and transitions. | Capture a transition and explain it from recorded inputs. Add event/variable/node breakpoints and actor stepping after proving safe evaluation control. |
| 7. Structural edits | Add states, transitions, modifiers and references. Stage, validate, link symbols/bindings, migrate compatible state, swap and retire old graph. | Determine graph vs actor-manager rebuild experimentally. Recover cleanly on failure; test actor unload, save/load, view switch, shared templates and synchronized clips. |
| 8. Calibration | Blender/FBX loop, timeline scrubbing, skeleton/IK and contact overlays, measured vs predicted curve fitting. | Repeat a recorded sweep after saving; report errors and preserve hand-tuned overrides. |
| **9. IDLE records — last** | Edit winning Skyrim IDLE records, preview selection, and persist a separate plugin patch alongside the assets. | Demonstrate a previously failing action now selects the intended IDLE and plays the expected clip through normal gameplay. Revert, export and verify again after restart. |

### Stage 2: graphical SpeedData editing

**Goal:** select an actor, drag a point on the live curve, verify the value
the graph received, then use the same revision in a new game with the preview
disabled. Keep authoring in the disposable profile until that round trip passes.

**Working first pass, 2026-12-24.** [Launch the editor](docs/locomotion-inspector.md#edit-and-save-a-creature-curve)
with `actors.py --project HorseProject --edit-speeddata`. The [two-horse
experiment](research/README.md#graphical-speeddata-write-back) verified a drag,
actor isolation, undo, redo, shared save and a cold load with no preview. For
the recorded test input the graph stored 282.976318 → 278.685730. Both horses
were idle. The subsequent [paced trot](docs/creature-measurements.md#horseproject-forward-trot)
used gameplay queries without a synthetic goal. The current process uses an overlay; disk persistence was checked
separately. The installed Data path is available for interactive saves; tests
write to disposable Data directories.

**Scope.** One local X at a time; successive saves accumulate. The UI can select
a state and heading independent of the current query. Moving to a different
actor or curve clears the local draft. Zoom, numeric entry, reusable drafts,
multi-point staging and shared preview before saving remain future work.
The resolver covers the stock animation BSA and a physical loose merged file.
Virtual profiles and split `.spd` write-back need separate precedence tests.

| Action | Scope | When it takes effect |
|---|---|---|
| Preview / A-B | Selected actor + graph | Next matching query. Restore by removing the overlay. |
| Save draft (planned) | Authoring workspace | Reopen the edits later; no asset deployment. |
| Apply shared (planned) | Every matching graph in this session | Next eligible query for each; reversible independently of disk. |
| Save to SpeedData | Every user of the saved project/state/heading | Replace the selected entries in the active SpeedData file. Keep the shared preview active for this session; verify disk persistence in a fresh process. |

Target design and remaining acceptance checks:

1. **Capture the source and freeze the target.** Resolve the winning
   `meshes/speeddatasinglefile.txt` from the active profile, including loose
   overrides, instead of assuming the stock BSA. Store a content hash and
   immutable original bytes. Use project, state key, stored heading ordinal
   and exact float bits, then point index. Keep actor/graph tokens only in
   the session. Follow the active query until a point is selected. If the
   actor turns, show the live heading separately and mark the edit pending.
   Never redirect an in-progress drag to a different curve.
2. **Make the existing graph interactive.** Keep goal **Y** horizontal and
   blend **X** vertical, labeled explicitly. Add hit-tested handles, zoom,
   numeric entry, keyboard nudges and a cursor tooltip with original, staged
   and effective values. Drag vertically first, preserving Y and clamping X
   to its neighbors. Capture mouse input during the drag. Escape cancels;
   release creates one undo action. Draw the original and proposed curves
   plus the actual runtime marker. Show the segment Skyrim selected even
   when it differs from the nearest line on screen.
3. **Publish complete revisions.** Replace the one-point override with an
   immutable, validated curve snapshot. Coalesce drag updates to at most
   one revision per render frame. At 63823, call the original, verify source
   agreement and scope, and evaluate the edited Y→X lookup in file order.
   Preserve the engine's exact equality, heading wrap and tail behavior.
   Pass through on a mismatch. Record revision, baseline, return, graph
   value after update and later blend use separately. F8 compares; undo/redo
   restores complete revisions. Switching actors clears local application
   but retains the draft. Shared application requires an explicit scope change.
4. **Replace only the selected entries.** Send a versioned, pointer-free
   patch (source hash, curve identity, old/new float values, revision) to
   the .NET helper. Show the resolved source path and changed entries in the
   inspector. Save back to the existing winning writable file at its actual
   path. No new mod, plugin or mod directory. If the merged cache exists
   only inside the BSA, initialize `Data/meshes/speeddatasinglefile.txt`
   from the winning archive bytes on first save, then edit that file directly.
   Verify loose-file precedence in the target profile. Never repack the BSA.
   If a project uses a standalone `.spd`, verify its format and precedence
   before enabling write-back; never silently redirect it to the merged cache.

   Re-read the current source, reject hash or old-value conflicts, and use
   HKSK to resolve the exact project, state, heading and point. For an X-only
   drag, replace just that four-byte float in a copy of the source bytes.
   Preserve all other bytes, including prior edits to other creatures, the
   directory listing, duplicates and empty states. Write a sibling temporary
   file, reopen with HKSK, check the byte diff and replay the trace. Back up
   the previous file and atomically replace it only if the source is still
   current. Rollback restores the backup or removes the first loose copy.
   Acknowledge the exact saved revision; a newer draft stays dirty. Track
   the running game's loaded baseline separately from the new disk hash.
5. **Creature acceptance run.** Start with two horses using `HorseProject /
   60 / heading 0`. In `creatures-5.json`, sequence 2433 queried goal
   277.073914 and returned 282.976318. Drag zero-based point 12 from
   X 275.5 to 270 at fixed Y 268.22278 as a test, not a recommended tune.
   Observe `HorseSpeedSampled` and verify the consuming blend separately.
   Run both actors through the same forward segment: local hit, unchanged
   peer, undo, redo, shared hit, save back to SpeedData, fresh process with
   overlay off, rollback. Check that the byte diff is confined to the selected
   X field and a second save for another creature preserves it. Verify exact HKSK replay,
   unchanged neighboring headings, missed state, stale-source rejection,
   cancelled drag and interrupted write. Repeat with `WolfProject` state 100
   for heading wrap and use `AtronachFlame` to check the no-sampler UI.
   Keep Saadia's known `DefaultFemale / 0 / 0` X 76 → 70 as a regression.
   Test every available curve offline at knots,
   midpoints, heading boundaries and above its tail. A curve change is a
   blend change; measure world speed independently.

**After that:** support moving Y, inserting and deleting points only after
testing altered search paths on repeated and non-monotone values. Never
sort or smooth the source implicitly. Of 49 projects, 41 queried SpeedData
and 38 had identified sampler-fed ladders. For the other eight, show MOVT
and clip references instead of claiming a live sampler edit. Permanent
actor-specific changes would require a separately loaded runtime preset;
the game's merged file has no actor key. MOVT record export is a separate
plugin-patch workflow. IDLE editing remains stage 9.

### IDLE: observe early, edit last

Record action, actor/target, chosen IDLE (source plugin + FormKey), event name,
set match/preload, actual graph dispatch, transition and activated clip as separate
observations. Correlate by actor, graph generation, time and event. A preload key
is not proof an event fired. Distinguish a missing candidate, failed parent or
child conditions, unmatched event, missing binding and rejected transition.
Mark unavailable observations unknown. Do not force an event to demonstrate a fix.

In the final stage edit conditions, parent/previous links and order, event (ENAM),
animation path (DNAM), flags, loop bounds and replay delay. Validate hierarchy
cycles, duplicate IDs, conditions, references, load order and masters. Investigate
runtime tree/cache refresh and reversible preview separately from disk overrides.
If safe live relinking is unproven, label the edit restart-required. Verify both
positive and negative actor/target cases. Reuse [SKAssets record reading](https://github.com/aerisarn-two/SKAssets/blob/main/src/SKAssets.Content/Havok/GameRecordReader.cs),
[Mutagen authoring](https://github.com/aerisarn-two/SKAssets/blob/main/src/SKAssets.Authoring/Creatures.cs) and
[CommonLib TESIdleForm](https://github.com/alandtse/CommonLibSSE-NG/blob/v22.3.0/include/RE/T/TESIdleForm.h).

## Runtime and authoring boundary

- **Native plugin:** owns engine references and render/input integration. Capture
  bounded samples, timestamp and sequence them, report drops. Render snapshots,
  never dereference borrowed graph pointers in the overlay. Queue commands for
  verified engine-safe execution points. Reset actor handles and generations on
  unload/rebuild. Keep SKSE/WineDbg native stops separate from editor trace triggers.
- **In-process C# components:** link .NET 9 NativeAOT into the same SKSE DLL.
  Reuse HKSK and HKX2Library for graph and cache I/O. Pass versioned identities
  and revisions across the native interface. Replay and Python are local research tools.
  Keep file I/O, validation, fitting and graph serialization off game threads.
- **Edit path:** validate bounds, finite values, key order, references and scope.
  Stage immutable overrides, publish a complete revision at a verified boundary,
  defer retirement until readers finish. Pass through on a miss. Never mutate
  global tables in place while jobs can read them. Invalidate derived caches
  only once their ownership and refresh paths are known.
- **Disk path:** debounce save/rename bursts, wait for a complete readable set,
  identify revisions by content, suppress self-generated writes. Reconcile
  conflicts with unsaved edits; keep the last valid revision on failure.
  Preview regeneration per field (duration, motion, events, dependent speeds).
  Preserve unrelated projects and original order; read back staged files before
  replacing the target file with a rollback manifest. Test cold load independently.

## Cache contracts to verify

- [`speeddatasinglefile.txt`](https://github.com/aerisarn-two/HKSK/blob/main/docs/speed-data.md): on 1.7.104 the query
  maps desired speed Y → blend input X by project/state/direction. Use the
  [HKSK `Sample`](https://github.com/aerisarn-two/HKSK/blob/main/src/HKSK/Cache/SpeedDataFile.cs) for runtime replay;
  `SampleForward` evaluates the authored sweep. Compare against raw engine
  results at bounds, between points, on direction wrap, and on missing keys.
  Show the sampler gate, whether the node actually runs, and whether the active
  blend consumes its result (see [HKSK SpeedSampler](https://github.com/aerisarn-two/HKSK/blob/main/src/HKSK/Speed/SpeedSampler.cs)).
   Resolve `iState_<name>` against the winning MOVT `MNAM` in the ESM/ESP load
   order. Display directional `SPED`, race override, actor-adjusted limits,
   controller request, graph goal and controller mode separately. Track query,
   generated weight and clip clock on their actual updates. Measure world velocity
   independently; label low-foot drift as an estimate until contacts are verified.
- [`animationdatasinglefile.txt`](https://github.com/aerisarn-two/HKSK/blob/main/docs/animation-data.md): a movement
  block can serve multiple clips. Cache join key, dense runtime index, and Havok
   binding index are different identities. Compare authored vs runtime key times
   (half precision observed), active clip local times, cached motion, Havok
   extracted motion and actor displacement. Compare cached HitFrame with emitted
  events. Separate gameplay displacement from visible pose and attack prediction.
- [`animationsetdatasinglefile.txt`](https://github.com/aerisarn-two/HKSK/blob/main/docs/animation-set-data.md): retain
  set ordinal as well as file name; trace key and hand matches, resource IDs,
  attack-to-clip associations and whether travel or speed drives AI reach.
  A file change alone does not establish that the consumer refreshed.

## Starting points

- [HKSK graph evaluator](https://github.com/aerisarn-two/HKSK/blob/main/docs/behavior-engine.md), [graph editing](https://github.com/aerisarn-two/HKSK/blob/main/src/HKSK/Behavior/GraphEditor.cs),
  [variables](https://github.com/aerisarn-two/HKSK/blob/main/docs/animation-variables.md), [events](https://github.com/aerisarn-two/HKSK/blob/main/docs/animation-events.md),
  [RE methods](https://github.com/aerisarn-two/HKSK/blob/main/docs/reverse-engineering.md). Use old addresses only as leads.
- [CommonLib graph](https://github.com/alandtse/CommonLibSSE-NG/blob/v22.3.0/include/RE/H/hkbBehaviorGraph.h),
  [active template/clone pairs](https://github.com/alandtse/CommonLibSSE-NG/blob/v22.3.0/include/RE/H/hkbNodeInfo.h),
  [clip generator](https://github.com/alandtse/CommonLibSSE-NG/blob/v22.3.0/include/RE/H/hkbClipGenerator.h),
  [file manager](https://github.com/alandtse/CommonLibSSE-NG/blob/v22.3.0/include/RE/A/AnimationFileManagerSingleton.h).
- [Open Animation Replacer](https://github.com/ersh1/OpenAnimationReplacer):
  `ActiveClip.cpp`, `ActiveAnimationPreview.cpp`, `Hooks.cpp`, `UI/UIManager.cpp`.
  Test same-name byte replacement separately from swapping known clips.
  [Behavior Data Injector](https://github.com/max-su-2019/BehaviorDataInjector):
  symbol maps. [Community Behaviors](https://github.com/Cassieandstuff/Community-Behaviors):
  compilation and serving vs replacing a running graph. [Haviour](https://github.com/Pentalimbed/Haviour)
  and [Sage](https://www.nexusmods.com/skyrimspecialedition/mods/175163): editor precedents.
  Establish a vanilla baseline before testing coexistence or hook ordering.
