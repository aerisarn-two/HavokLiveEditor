# Runtime evidence — 1.7.104.0 Steam x64

## Graph RNG on 1.7.104

2027-01-01. The first HorseProject stream lacked RNG observations.
An offline seed fitted to the initial choices diverged at step 453.
`AF9070` (59406) loads the generator from graph +78 at `AF91B9`,
then reads, advances and stores word +4 at `AF91C5`–`AF91D1`.
Mode 21 signal 26 reads the seed at +0 and the current word at +4
immediately before publishing the frame. No change to the frame layout.

`stream-9o9fmdo1`, PE `30af638e`, private DLL `601f44f7`, Replay
`fe4e8a20`, root `4c8bb97e`. Manager and dispatch checks passed.
All 3,246 frames and 4,982 signals matched the stopped capture in
order with zero drops. FF00081D:G17 seed 761373157 first published
1342854495 after two draws. FF000821:G18 started at 957859867.
18 and 17 random draws respectively, 1,623 updates each. The four
commands succeeded at draws 6/16/22/25; the peer kept updating.
HKSK `--compare-hle` verified all 1,623 subject RNG words using
only the initial seed, 13,744 state observations, 6,219 clip bindings
and clocks, 572 machine deliveries and 6,492 independent word reads.
`IdleStop` was generated at publication 1271, but received before the
update at 2365. The latter is a supplied input. Next: record the
notification origin to disambiguate identical names automatically.

## Graph stream on 1.7.104

2027-01-01, [protocol and lab](../docs/graph-debugger.md#live-graph-socket).
HLEJ mode 21, existing graph hooks and motion slots, no new addresses.
The graph trial uses the mutually exclusive reload inbox at +34,819,760:
sequence, consumed, and five uint32 fields at +32 (actor, generation,
expiry draw, operation, root event index). The game task checks the live
manager under its update lock, then releases the lock before notification.
Signal 25 records serial, operation, result and graph generation.

`stream-ida_xqd4`, PE `30af638e`, private DLL `3757e332`, Replay `fe4e8a20`.
`BearProject --exercise attackStart_Attack2` reached SKSE initialization,
manager checks and the end-of-trial camera switch. All 3,246 frames and
337 signals matched the stopped capture in native publication order,
zero drops. A FF000803:G17, B FF000807:G18, 1,623 updates each.
At draw 7 the subject received child event 63, ordinary predicate true,
mirrored false, RootBehavior 0 → 22; parent 49 stayed in state 2.
Attack2 binding 3 appeared on draw 8. Commands returned true at draws
7/17/23/26. On 18–23 the three clip clocks stayed at .16667/.05248/.233,
advanced to .18333/.05748/.24967 at 24, held at 25–26 and resumed on
27 with Attack2 at .2. This tests a zero-delta update, not world pause.

`stream-f3tlw774`, same DLL and PE. HorseProject (`4c8bb97e`), two
simultaneous clients: socket exerciser and withdrawn Tk viewer. FF000800:G18
received event 129 on draw 7, RootBehavior 0 → 21, Attack1Behavior state 1
and Attack2 binding 1. Its local time stayed at .16667 during 18–23,
advanced to .18333 at 24, held until 26, then reached .2 at 27. Peer
FF00080B:G17 kept updating. All 3,246 frames and 1,757 signals matched
the bulk decoder. The viewer followed 273 cursor positions, scrubbed back
to step 13 and disabled controls at EOF. Replaying the bear recording
showed event 54, state 22 and 84 variable rows at step 21. Next: compare
the same selections with managed execution, including the referenced root.

## Profiled numerical tuning on 1.7.104

2026-12-30. Same PE, no new addresses. Private adapter, slot `hoarvor`,
`hoarvor-alert-207finm3`, DLL `e4d901f8`, source behavior `e67f513b`,
preview `89b86235`. Replay `f4b4b739` reproduced the staged preview and
receipt byte hash after adding consumer readback. The standalone C++20
test covers the additional first-sample guard. See
[profile format and adapter contract](../docs/graph-debugger.md#exposing-graph-constants-for-a-live-exercise).

- A FF000800, B FF00080B. Serial 1 set existing gather/cross to 11/.4.
  Serial 2 ramped BrakeToPivot .45→.32 s. Reject this trial: the lowest
  foot reached +.940 on the diagonal, unsupported at draws 434–436.
  Variable readback does not establish a change in transition duration.
- Serial 3 restored .45 and changed braking magnitude .25→.21 and lead
  6→12, plant floor .06. Serial 4 froze the loop. Control preserved
  6/1 and .25/6/.06/.45 throughout. The **consumer** stride weight
  stepped .751→.541→.331→.121→.060 across each reversal, at draws
  2450–2454 and 6329–6333. At fixed values [1293,6646), independent NIF
  replay measured 27,013 loaded foot pairs, peak horizontal slip 3.680
  (left rear, draw 2453), peak local step 5.758, root step 1.576 or less,
  lowest foot range −.441 to +.495. Zero unsupported or missing draws.
  Earlier `hoarvor-alert-lq83fn8r` measured 4.346 at this handoff.
  After the startup sample limit keep the player request-2 path into
  `motion::attach` alive: otherwise finish sets done but never queues the
  camera switch. Serial 5 returned normally at draw 6647, zero dropped.
- `chosen.json` → `candidate.hkx` `1da6b5ea` retained the ordinary
  assignment and no preview symbols. Existing project inputs are outside
  this profile and must be transferred separately. The production selection
  test caught partial stride at the lateral MOVT ceiling of 15, despite
  passing the slip check. Test steady gaits separately. This was calibration,
  not cold release evidence. Direct child weight passed HKX round trip
  only. Stale source, duplicate names, wrong literal, existing binding,
  parametric axis and out-of-range value were rejected before output.

## Tiled Linux labs on 1.7.104

2026-12-30, same PE and Replay as below, no new addresses. KDE Wayland
with XWayland, primary DP-4 1920×1080, usable 1920×1013. A custom INI of
960×540 alone produced a 1920-wide game. A temporary preferences mount
plus matching custom settings produced borderless 896×504 clients.
`check_slots.py lab-a lab-b` verified both INIs and loader isolation.
Four simultaneous quadrant leases were distinct; a fifth or a conflicting
explicit request returned 75. This was a lease check, not four games.

`xwininfo` reported **IsViewable** at `+32+1` (guest PID 204) and
`+992+1` (172), with both counters advancing, observed together at 575/429.
`lab-a/live-graph-ucvv6ts0`, DLL `075d2cad`, 1344 draws: Attack2
34/30/34/40/34, control 34. `lab-b/live-arena-9_ls2aam`, private DLL
`31878e8c`, accepted a live freeze and rendered 1302 times at the
checkpoint. Its contact trial was rejected at draw 1391 for a floor seam.
`SKYRIM_QUADRANT=4` with the previous probe DLL also positioned
`lab-a/live-graph-5hxw403u` correctly at +992+507, Attack2 34/30/34.
Only probes rebuilt with the new inspector have the compact overlay.

## Named Linux labs on 1.7.104

2026-12-30, PE `30af638e`, Replay `d7e619c6`, no new addresses. Workspace
scripts `skyrim-session.sh` `2a88988c`, `native-env.sh` `9ae36caf`,
`debug-skse.sh` `2cd738e7`. `check_slots.py lab-a lab-b` ran Wine and the
SKSE version check concurrently. Separate PID namespaces and prefixes,
different starting cells read through Wine's Personal folder, distinct
mappings, private plugin copies and both host socket replies verified.
The same slot and the unnamed launcher conflict (75); the converse was
also tested. A fresh prefix needs both zlib DLLs before wineboot. Overlayfs
returned ECONNREFUSED from the host despite a visible socket; bind mounting
the lab directory preserves the socket inode.

Two **sequential** game runs, both stopped at `SKSE64_Initialize` in
`skse64.cpp:173`, verified the manager pointers and exited cleanly:

- `lab-a/live-graph-l4iideb2`, DLL `f7b22964`, 1,038 draws, 2,072 graph
  frames. A FF000802 G17/19/20/21/22, Attack2 at 1/1.15/1/.85/1,
  HitFrame steps 34/30/34/40/34. B FF00080E G18 always 34. Offline replay passed.
- `lab-b/live-arena-oj9i0kzy`, private DLL `cac78dfc`, 1,258 draws, 2,502
  graph frames. Host status at 185, bounded REAL .280→.290 at 224 on
  FF000801 G17, FF00080C G18 unchanged. Seven damage contacts with fixed
  values. `abort` from the host after return to rest. No dropped graph
  frames in either isolated run.

**Simultaneous gameplay**, same PE, DLLs and Replay. Host evidence in
`build/slots/parallel-c7asvv0l/`: `runs.json` records both commands and
trace paths, `events.jsonl` the process identities and controller replies,
`draws.jsonl` the two mappings on one monotonic clock. WineDbg stopped
at `skse64.cpp:173` in both games. Distinct host PIDs 3639192 and 3639129,
PID namespaces, prefixes and mapping inodes. From 28.9529 to 62.7870 s,
160 paired observations with both draw counters advancing and neither
trial done. A synchronous host command left a 2.0845 s sampling gap;
the games advanced 60 and 51 draws across it.

- `lab-a/live-graph-3b3sgaml`: draws 43→1031 in common. Attack2 steps
  34/30/34/40/34, control always 34, both revisions restored. Offline
  verification reproduced the single-game result.
- `lab-b/live-arena-dctrja4e`: draws 1→755 in common, including 28.00 s
  of combat and two confirmed contacts. The host command changed one REAL
  at draw 224 during the other game's first revision (draws 313–319).
  G17 subject and G18 control stayed distinct. Five contacts in total.
  Over the first 1,000 combat draws, host sampling measured about 20.1
  draws/s versus 20.8 alone; the workloads differ with AI decisions.

2,060 and 2,600 graph frames, zero drops. Both drivers exited 0 and
removed their temporary game directories and INIs. This checks concurrent
tuning and graph timing, not a guaranteed wall-clock render rate.

## Direct inputs on 1.7.104

2026-12-30. `live-arena-eht3te7x`, PE `30af638e`, private exercise DLL
`523eb00c05176f96f7663526acc1880f704f4e9c156c03a0eb74c65f5e6d8f81`.
One encounter [143,6902), FF000805 G17, FF000808 G18 control, FF000810
opponent. Three authored REAL inputs. Nine manual ramp steps plus two
automatic adjustments at 4154 and 4351. On 486–488 the first value read
.257/.269/.280 on A, .245 throughout on B. No manager swap. Direct sensor
and independent reconstruction agreed within .0001. The input changes
were consumed during the action; foot slip still failed in turns.

`native/live_inputs.h` extracts the bounded update from that private
prototype. Test separately with `c++ -std=c++20 research/test_live_inputs.cpp`
and run the resulting executable. Covers ramp, hold, reversal, invalid
values, actor/generation changes, stale draw and partial failure. Next:
exercise the extracted helper on another motion sensor.

## Open AI exercises on 1.7.104

2026-12-30. `live-arena-tdag_0_8/trace.json`, PE `30af638e`, private
exercise DLL `a92cf22f0415d06e4f3c901ca76c430cbfb78c42750484044f67d254f8bd31d4`,
Replay `d7e619c6`, no new addresses. The driver stopped after three edits
out of six allowed, returning `finish` on the original project after replay.
The subject FF000810 used G17/20/21/22/23/24/25. Discard, attach and
restore: 952/977/1829, 2667/2692/3570, 4371/4396/5208. Control FF000815
remained on G18. Independent opponent FF00081D. Seven encounters with
damage, no unresolved floor samples. 6,040 measured draws, 12,066 graph
frames, 6,195 signals, zero drops. The external driver suspended admission
between encounters for 186, 2,070, 1,086 and 6,951 render callbacks.
No continuity claim across these intervals. No screenshots.

An earlier run cut off an attack while the native attack state was 1.
The actor followed the target without attacking even after restore. Wait
for both attacks to end and check native state as well as graph pose.
Requiring the independent control to stop walking also caused false
timeouts. Next: close the numerical feedback loop inside a running fight;
reserve manager replacement for structural edits.

## Local variable insertion on 1.7.104

2026-12-30. [Reproduction and limits](../docs/graph-debugger.md#insert-local-variables-in-a-live-revision).
`live-graph-o3e24dsm/trace.json`, one launch. PE `30af638e`, private
`locals-lab/HavokLiveEditor.dll` `f7b22964cc3da95447267844c8db2575542037535a4502fdfe4f7932d09574f7`,
Replay `3576df1d`, HKSK `d6c6a7cf`, index Replay `fe4e8a20`. No new RVAs.
32893 builds a separate manager. Audit 63557 (+BCA010) against each active
wrapper's own words, including shifted indices. Do not copy the old cache.

* With the same rig and 53 animation slots the original contract rejected
  `ff91e98b` → `5c37319b`: 109 → 112 variables, 23 shifted.
  Declaring one REAL at 86 and two BOOLs at 90/91 allowed
  private owner 2 `3ba59ce5`. Discard/install/restore draws 177/202/352.
  On FF000800, a movement state INT32 resolved 89 → 92 → 89,
  getter value 1 each time. New locals read zero at rest. The stationary
  command does not measure reverse support under load.
* Second owner `560ee6ab` at 506/531/681 appended `hleProbeFast` BOOL 109
  and `hleProbeRate` REAL 110. Both the holder and graph reported true and
  1.25 on draw 556. Binding 14 ran at 1.25, HitFrame step 24 vs 29 before
  and after. FF000800 generations 17/19/20/21/22, FF000809 stayed on 18
  with 109 words, playback 1 and step 29 for all five inputs.
* 833 draws, 1,654 graph frames, 4,076 signals, 1,648 poses, no drops or
  DDS. Ten audits: 1,095 word links, 1,065 scalar reads, 30 vector components,
  790 event lookups, 50 bound channels, cache before/after. WineDbg breakpoint
  8 at +8F8DE0; exited and cleaned up. Next: inspect the two planted-foot
  outputs during actual retreat, braking and restart.

Replay `d7e619c6` selects the clip by argument and the modifier list by
its enabled speed sampler. Offline regeneration of owner 3 produced all
three private files byte for byte. Renaming the project nodes and clip
also returned 1.25. Replay both suites (15 tests including corrupted
bindings, cache and getter):
`HLE_LIVE_TRACE=build/havok-live/live-graph-ggihn981/trace.json HLE_LOCAL_TRACE=build/havok-live/live-graph-o3e24dsm/trace.json python3 -B -m unittest discover -s HavokLiveEditor/research -p test_live_graph.py`.
The 88 graph tests also passed.

## Live creature revisions on 1.7.104

2026-12-30. [Launcher and contract](../docs/graph-debugger.md#live-creature-revisions).
Same unpacked PE `30af638e`, 494 IDs, 76 RTTI tables, 104 slots.
`build/havok-live/live-lab/` private DLL `438e6308a95a70f93a84dc5c2308cd8166a09bf22f07978267a71d73b81c4eb3`,
Replay `35501db9`, HKSK `d6c6a7cf`, index Replay `fe4e8a20`. No new RVAs.
Live commands use mode 20 of HLEJ. Append the private source index during
capture rotation; keep old indices valid. Stage via the original 32893
hook and validate `numStaticNodes` against indexed nodes minus the graph.
Each revision has distinct project, character, behavior and root names;
the wrapper keeps the original gameplay project. No variable migration.

* `live-graph-oqeu0ymj`: the first rest predicate rejected `Idle` because
  two auxiliary clips were also active on slot 0. Match the complete resting
  signature observed on both actors. `live-graph-j684ze6u`, DLL `99cbabf9`:
  five playbacks per actor. A 1/.8/1/1.2/1, B all 1. `live-graph-du0tw2z8`
  then loaded an existing behavior file and computed a second edit from the
  original HitFrame receipt after restore.
* `live-graph-f3zsfeu8`: Horse head and tail choices differed, so no change
  was admitted. `live-graph-zzbq1thb`, DLL `5a6e6f90`, used the previously
  proven `RootBehavior:0` contract and the same generic loader. Validated
  discard 222, attach 248, restore 438. FF000801 Attack2 1/1.15/1,
  HitFrame steps 34/30/34, FF000821 all 34; 1,247 frames and 927 signals.
* `live-graph-7ay8bqqv`: wrapper bone table did not resolve all markers.
  Read the bound scene model by exact name. `live-graph-2dpa8pf_` then
  showed a world snap near 980 units on both actors in the final action
  despite correct clocks. Rejected by the new continuity check. Spawn on
  the QASmoke course strip; skip the draw-12 camera-relative relocation.
* `live-graph-ggihn981/trace.json`, final DLL, loose behavior
  `c7bb06ba`, 289 static nodes, 109 words. FF000801 G17/19/20/21/22,
  discard/attach/restore at 176/201/351 and 507/531/681; four retirements.
  FF00080C stayed on G18. First input file `1b04720d` → `7240ff8d`;
  second, measured G20 at step 29 and computed .84058 for `hit:35`
  → `588f0f4b`. Ten attack inputs #51 → state 6 → binding 14 →
  HitFrame → attackStop. A 29/25/29/35/29 steps, B all 29. At 60 Hz:
  833 draws, 1,658 graph frames, 430 signals, zero drops, 1,652 poses
  with eight direct markers. Six terminal poses unavailable by design.
  Head excursion 29.856–30.108 units on A, toes ≤.951. No damage or ground
  claim from these commanded attacks. WineDbg ended at +8f8de0.

Replay the eight control and corruption checks with
`HLE_LIVE_TRACE=build/havok-live/live-graph-ggihn981/trace.json python3 -B -m unittest discover -s HavokLiveEditor/research -p test_live_graph.py`.
The 88 existing graph tests passed. Next: recover idle after an autonomous
duel and include the final contact grid between successive revisions.

Run commands from `~/Dev/skyrim`. Use the unpacked executable specified in
the workspace's `AGENTS.md`; stop if absent. No cross-version address assumptions.
The 1.6.1170 notes in HKSK describe candidate behavior, not verified addresses here.

## In-process editor

2026-12-25, Steam 1.7.104.0 x64, SKSE 2.3.1, Address Library v13. No new
relocations. The [Windows archive test](../editor/README.md) linked NativeAOT
`Editor.lib` SHA-256 `5a196095ab702f7f6ab78f310672ba14bfa951d1f8188b66cc007f0f151270ca`.
The original raw LZ4 attempt failed on the framed stream; switched to LZ4
Streams. With a disposable copy of Skyrim - Animations.bsa the test passed
HorseProject state 60 heading 0 point 12 X=270, Attack2 travel 0.75,
synchronized HitFrame 0.9 s (cache and animation), MovingAttack 0→1 and
interleaved Attack2 write/watch. Each restore removed the generated overrides.
The archive test substitutes identity transforms for the live sampler.

The initial in-game picker opened from the Release DLL without a file-backed
session. The live test used two EncHorseGrey actors in a disposable game.
IDs 59253/59257 (RVA 0xae8210/0xae87d0), 65539/65509 (0xc4ca40/0xc4a1b0).
First export of Attack2 filled 41 frames × 53 tracks but failed the rotation
or scale check. Normalizing only near-unit sampled game rotations fixed the
export. External revisions still require normalized rotations. The archive
test now includes truncation, rejection, refusal of a stale save and recovery
on the next complete revision. All nine stages and 81 research tests passed.

Input focus was intermittent during WineDbg stops. A separate local fixture
replaced keyboard reads, spawned test actors and copied the DX11 back buffer.
It is not the package DLL. In the Bannered Mare run (fixture SHA-256
`cf4f7021126aab860fce95295b29e4fe2052ace47c80eb351b859a6bdc2ea849`),
F10 → horse FF000830 → F6 resolved HorseProject automatically. Live HKX /
Attack2 binding 1 exported 41 × 53 transforms (108,256 bytes). The engine
sampled revision 1. F10 returned to the browser and AnimationData recorded
43 samples in the same process. End cleared the session; F10 reopened it
with 268 new samples. Only one horse was visible in that run.

The QASmoke fixture (`22640c93a4634bf6c2d258e35c9494fe81468121c81e676b475aa9de0e940e72`)
replayed the same attack on both horses. At 0.667 s (draw 304) the
[Horse_COM result](../screenshots/creature-guide/live.png) was 110.554
on FF000807 and 103.554 on FF00080A; scene transforms were 110.389 and
103.389. Only the target sampled revision 1. The save wrote
`meshes/actors/horse/animations/attack2.hkx` SHA-256
`0a981ae688afc12e9104c0fd7eca91c5c0ae1aafa409aea6cf3fbc7ab4db8be2`.
After F8, both had the original 103.554 (scene 103.389) at the same clock
on draw 470. The uninstrumented local Release build at `1aa47dd` was
`44a83129470f472f606b930b20b5dba486f85753ce0248ea9369c33d8532d55d`.

Cold check: copied the exact saved override into a fresh disposable Data
directory at the same path. At draw 138 both FF000807 and FF000812 read
[110.554 at 0.667 s](../screenshots/creature-guide/shared.png) with no
preview revision; both scene nodes were at 110.389. Opening tools again and
restoring the latest save returned state 5 and removed the loose override.
The installed game directory was not a writer destination.

The same process then returned to Actors and ran the 95% MOVT preview for
2,600 more presents. Four updating graphs crossed the old 8,192-sample
limit. The history counter went 5,868 → 524 across a refresh. At draw
2,666 the controller still returned 78.4/335.1 u/s (walk/run) on the player
control, and F8 restored 82.5/352.8 by draw 2,675. The refresh clears
measurement slots only, when the hook readers are idle.

Separate F6 switching check on horse FF000801: SpeedData state 60 heading 0
→ AnimationData → Attack sets, 216 / 214 / 212 graph samples respectively,
without returning to the main menu. Attack sets matched archive
`FullCharacter.txt` to loaded owner 0, Attack2, HitFrame 0.5667 s and travel
126.81 units. There was no melee context during this switching check.

### Changing saves during Live HKX

Steam 1.7.104.0, SKSE 2.3.1, dedicated WineDbg profile, QASmoke. The local
fixture saves two EncHorseGrey actors to a new named save outside the regular
Saves directory. It uses CommonLib's `BGSSaveLoadManager` on the main task
queue. The fixture alone calls Save (35727, RVA 0x6227f0) and Load (35728,
0x622f30) through the singleton (403340, 0x3223e60). The plugin listens for
SKSE messages. No save/load detours are installed by HLE.

Regression on the 0.2.0 code (fixture SHA-256
`752504e17cab4d5ab4773deb5a6315b00ae00f97d982d183252b2e7d90689540`):
loading during a +7 Horse_COM preview on FF000805 cleared revision 1,
the target and measurements. F10 found FF000805 and FF000808 again.
On the second load, delaying catalog startup after F6 kept the control
state at zero through PreLoadGame and PostLoadGame. The old picker reached
state 1 after the delay was released. The previous check missed both that
window and pending tool switches.

With the load barrier (fixture SHA-256
`4055b36abd769de7f8fdfd313876578f07454bfbd22179d2fca9a72c4133188e`),
WineDbg stopped once at `SkyrimSE.exe.unpacked+0x6227f0` and twice at
`+0x622f30` from `BSTaskPool::ProcessTasks` (`Hooks_Threads.cpp:31`).
RCX matched `[0x143223e60]` (`0x7c76fc71ecb0`); the name in R9 for Save
and RDX for Load was `HLELoadCheckD275`. Both loads delivered SKSE messages
2 and 3 with successful result. Trace SHA-256
`4635d5a61f6006ca5066909a402c3a48c1eb3a80b65f62c928b6214f9ab33a9a`.

1. At 0.68333 s in HorseProject / Attack2, FF00080B sampled revision 1,
   Z 110.805, versus FF000814 at 103.805. Load retired the watcher, selection
   and samples. Truncating the old work file after load produced no new
   revision. F10 found the same references in 396 fresh graph samples.
2. Load while reading the catalog again started at state 0. The worker
   reached state 1 during shutdown but the picker stayed closed. F10 → F6
   reopened Live HKX, exported 41 frames and sampled revision 0 on both
   horses: Z 103.805 at the same time (scene 103.554). No loose HKX was
   written. The disposable save and co-save were removed.

Repeated after covering activation between the picker and capture start
(fixture `fc817734d2a9aee94149cf15901446dba0c6de0d8687702ad446da4886931910`,
`inprocess-world.log` SHA-256 `eff02818bf8b713adb2740abe25b780cd6e0cd21560eea9af34541ca033b2f3c`).
At 0.66667 s FF000807 / FF00080B went from 110.554 / 103.554 to
103.554 / 103.554. The second 108,256-byte export used a new path.
Writing a valid revision to the previous path did not affect the new session.

The uninstrumented Release DLL
`ae7be48400ab744b1c4c9f2cb29b20a773285503ae387c736a53c42bda83db06`
used keyboard input and a separate local test DLL for Save/Load only.
Fixed-count Present stops sometimes preceded PostLoadGame or recycling.
Instead, WineDbg stopped at `onMessage` (+0x2abd0): message 2 with the
gate open, then message 3 with result 1, generation 1 and gate 0x90000000
(loading and closed). Present → picker → `inspector::recycle` (+0x2bdb0)
ran with 0x80000000 (closed, no readers). Player MOVT returned
82.1425/352.766 → 78.0354/335.128 u/s before load and the original pair
after F10. A second preview, undo, End and reopen passed. The debug
sessions ended. All 81 research tests passed, as did the C++ check below
under both GCC and MSVC. Next: test two different saves on native Windows.

The portable callback check covers overlapping reads, a load completed
between presents during a tool switch, and NewGame during a history refresh:

```bash
c++ -std=c++20 HavokLiveEditor/research/test_capture.cpp -o build/havok-live/test-capture
build/havok-live/test-capture
```

### Switching camera views during Live HKX

AE 1.7.104, 2026-12-25. Temporary two-horse Release fixture
`fc69bc66a9c18eb59a4b7e9b8cd34bd7bcae7f27c23f440fd59c3a700bb52319`;
`build/havok-live/inprocess-camera.log` SHA-256
`91bea332a78c3b6ab2f7a327ab12c558f278c33c9228e90042644edf742d0813`.
During Attack2 revision 1, WineDbg stopped at `SkyrimSE.exe.unpacked`
`+0x8f8f40` (50796) and `+0x8f8de0` (50790), both via the fixture and
`BSTaskPool::ProcessTasks` (`Hooks_Threads.cpp:31`). RCX matched camera
400802 (`0x143245380`, vtable 214859). `currentState` at +0x28 matched
slots 0 → 9 → 0 at +0xb8, checked after 90 draws per switch.

FF000805 G16 retained the +7 Horse_COM Z edit; FF00080A G17 stayed stock.
At 0.900 s during both switches, sample Z was 116.277 vs 109.277 and
scene Z was 115.801 vs 108.801. At 0.66667 s before switching and on
each F7 replay, sample Z was 110.554 vs 103.554. After F8 and replay both
read revision 0, Z 103.554. End cleared the session; no loose override.
This tests creature animation sampling, not player graph replacement.

## Standalone SKSE inspector

2026-12-25, Steam 1.7.104.0, SKSE 2.3.1 Debug under WineDbg, Address Library
v13. Release x64 DLL SHA-256 `5317e5fb557530d043222e15c687e4dec70610daebecb3a35967c629baa52b0d`,
CommonLibSSE-NG `67a9b37beb0c5c1af7159b75cea860991c4a077f` built from source.
In a disposable Bannered Mare session without `hle-session.bin`, `hle-curves.bin`
or a request file, stopped at the sampler and checked the plugin caller.
The first attempt timed out counting sampler calls and X11 returned black images.
The second used swap-chain Present stops and captured the game window.

- No samples or draws before F10. [Eight graphs](../screenshots/standalone/actors.png)
  after F10; the camera request stayed zero. Enter, PgDn, F8 on player `00000014`,
  MOVT `0003580D`: [forward walk/run](../screenshots/standalone/movt.png)
  82.5/352.8 → 78.4/335.1 units/s at draw 71. A second F8 gave
  [82.5/352.8 at draw 78](../screenshots/standalone/undo.png). These were
  controller limits while idle. End stopped at 512 samples and 79 draws;
  no further samples after 15 presents. No `hle-*` file created.
- Laboratory regression: Debug DLL `3b0c0f5ec72a8074228d57c1b767de88900e72328cd57e34a20f6f3bd29f84b0`,
  `actors.py --movt-smoke`, 14,512 reads, 7,150 controls, seven edited actors
  with stock reads after undo. Python discovery: 81 tests passed.
- Next: on Windows, load a save before F10 and reload during a preview.
  In a separate launch let the 8,192-sample buffer fill and confirm cleanup.

## Address Library policy

Use the official v13 `versionlib-1-7-104-0.bin` in `build/commonlib-debug/Data/SKSE/Plugins/`.
The 435,162 entries previously matched [alandtse's CSV](https://github.com/alandtse/skyrim_vr_address_library/blob/830be336f2027ae03c2a7a4a9a66965afb27f030/offsets-1-7-104.0.csv).
After an upstream update, stage the matching version, verify provenance and format,
compare with the corresponding CSV and rerun the CommonLib consumer. Verify every
used ID against the actual PE and live process. Keep runtime, RVA, ID, evidence
and status together; account for ASLR using the loaded module base.

For a verified ID missing only from a header, use a named project relocation.
For a genuinely missing or conflicting mapping, record the evidence and affected
versions, disable the dependent feature and prepare an upstream correction.
Never invent IDs, use a nearest-neighbor ID, or silently patch the official file.
Recheck the released mapping before enabling the feature. Keep unverified build
offsets in research, outside plugin code.

## Reproduce the checks

```bash
python3 HavokLiveEditor/research/verify.py
python3 HavokLiveEditor/research/verify.py --live
```

The first command verifies the pinned PE and database hashes, all ledger IDs
against v13 and the CSV, plus RTTI and dispatch slots. The second also starts
and ends a disposable display-backed session using the dedicated Wine prefix.
It resolves the actual image base, checks each stop and reads manager pointers.
Use only with no other debug session active. Log: `build/havok-live/cache-startup.log`.

To refresh the local Ghidra project after ledger changes, close its GUI first:

```bash
out="$PWD/build/havok-live"
scripts="$PWD/HavokLiveEditor/research"
~/Dev/dos-decomp/tools/ghidra_12.0.3_PUBLIC/support/analyzeHeadless \
  "$out/ghidra" SkyrimAE -process SkyrimSE.exe.unpacked.exe -noanalysis \
  -scriptPath "$scripts" -postScript CacheTargets.java "$scripts/ae-1.7.104.tsv" "$out"
```

For first import, create `"$out/ghidra"` and replace `-process SkyrimSE.exe.unpacked.exe`
with `-import "$HOME/.local/share/Steam/steamapps/common/Skyrim Special Edition/SkyrimSE.exe.unpacked.exe"`.

## 2026-12-23 — initial handoff

SKSE 2.3.1 Debug, CommonLibSSE-NG v22.3.0, WineDbg. Existing tests: 114 passed;
the CSV comparison exercises a mock module, not live animation dispatch. The
official address file is staged for tests; check game deployment before plugin use.

## 2026-12-23 — cache bootstrap

The [address ledger](ae-1.7.104.tsv) records **AE IDs and RVAs**, not preferred
VAs. All listed entries already have IDs. No update to v13 required. The `HLE_`
names in Ghidra are project annotations, not original symbols. Ghidra 12.0.3
project `build/havok-live/ghidra/SkyrimAE.gpr` was imported from the unpacked PE
without whole-program analysis. [CacheTargets.java](CacheTargets.java) labels the
ledger and decompiles eleven targeted functions into `build/havok-live/`. Cross-check
against `objdump -d -Mintel` and HKSK `PE.rtti_vftables`. Keep generated files local.

WineDbg stopped at `SKSE64_Initialize` (`skse64.cpp:173`), module base
`0x140000000`. With DISPLAY and WAYLAND_DISPLAY cleared, startup faulted at
RVA `0x10120a6` dereferencing a null result after `CreateDXGIFactory`. The
speed-path initializer was already past by SKSE init (path handle non-null).
Use `./debug-skse.sh runtime` with the desktop display for cache probes, not
the helper that clears both display variables. Display-backed trace:

| Constructor | ID | `this` RVA at entry | Return RVA in ID 32719 | Published pointer ID |
|---|---:|---:|---:|---:|
| Animation data | 32571 | 0x3204700 | 0x549934 | 401553 |
| Animation set data | 32624 | 0x32046c0 | 0x549951 | 401554 |
| Speed database | 63820 | 0x3204760 | 0x5499c1 | 402596 |

The three file strings are initialized by IDs 5287, 5290, 8870 respectively.
Each constructor passes the corresponding handle to the same resource function.
The speed interface pointer (409304) is initially null; at 32719 + 0xEF it
points to the speed storage after publication. This proves initialization order,
not that every project loaded. Logs: `build/havok-live/winedbg-{startup,display}.log`.

### Speed path — static findings, 1.7.104 only

- HKSK RTTI recovery agrees with CommonLib's `Offsets_VTABLE.h`. In the loaded
  game, modifier table 232717 slot 5 points to 63306, manager table 232884
  slot 1 to 63823 (zero-based). WineDbg confirmed the caller instructions.
- At 63306 + 0x6D the indirect call passes `RCX` database, `RDX` context,
  `R8D` state, `XMM3` direction, `[RSP+0x20]` goal (at callee entry `+0x28`).
  Inputs come from modifier +0x50/+0x54/+0x58; the result in XMM0 goes to
  +0x5C. A null database passes the goal through. Do not infer the full modifier
  signature from its decompile: an unused timestep may be omitted.
- Query follows context → character (+0) → graph (+0x58) → userData (+0x30)
  and supplies the address at userData +0x1F0 to the project lookup (63831).
  CommonLib's `BShkbAnimationGraph::projectName` and `holder` (+0x210) were
  confirmed in the gameplay probes below. Keep both local to the query. Lookup
  manipulates references; do not retain its returned object as a borrowed pointer.
- Query checks the byte at 385983 after project lookup. The PE setting record
  names it `bUseSpeedSampler:Animation` (default 1). Check this gate even with
  a loaded merged file. State and direction records are 0x20 bytes, array data
  at +8, count at +0x18. State must match exactly; direction uses lower bound
  and wraps. Points have stride 8, `{blend input X, speed Y}` in memory; search
  the second float. Interpolation begins at (0,0), skips division for widths
  ≤ FLT_EPSILON, and returns the goal for a miss or above the last point.

### 2026-12-23 — repeatable probe and local model continuity

`verify.py --live` passed: 24 IDs, three RTTI tables, two dispatch slots, SKSE
init, all three constructors and the post-publication stop. Each manager pointer
matched the expected storage, and the published speed object used table 232884.
The session ended and no debug processes remained.

Run `./debug-skse.sh runtime` directly, never via Steam. The system watcher
`/usr/local/sbin/game-mode-watch.sh` looks for a process named `reaper` with
`SteamLaunch AppId=…` on its command line, not Wine, SKSE, the game path or
Steam environment variables. With Skyrim stopped at the publication breakpoint
across a watcher interval, `/run/llm-mode` stayed `llm` and the qwen4/igpu
service PIDs stayed 2871042/2873865 before, during and after the probe. No
watcher change required. An independently launched Steam game still triggers it.

## Gameplay probes

2026-12-23, same pinned executable, desktop display and debug prefix. From
the workspace root with SKSE, CommonLib and the v13 database built/staged:

```bash
export DOTNET_ROOT="$HOME/.dotnet"
bash HavokLiveEditor/build.sh
python3 HavokLiveEditor/research/speed.py --count 6
python3 HavokLiveEditor/research/speed.py --moving --count 16
data="$HOME/.local/share/Steam/steamapps/common/Skyrim Special Edition/Data"
dotnet HavokLiveEditor/research/Replay/bin/Release/net9.0/Replay.dll \
  "$data" build/havok-live/{speed,moving}.jsonl
python3 HavokLiveEditor/research/preview.py
python3 HavokLiveEditor/research/preview.py --cold
```

Run one at a time. These start disposable `WhiterunBanneredMare` sessions
using an exclusive, temporary `SkyrimCustom.ini` in the Wine user's Documents.
An existing file blocks automation. `speed.py --manual` instead lets you
enter gameplay yourself; the probe still terminates that process. The preview
uses `HLE_SANDBOX=1` with `./debug-skse.sh runtime`: an isolated directory
under `build/havok-live/game` links the exact unpacked executable, stock
archives, masters, DLLs and local plugin. The launcher checks file identity.
Only the cold test adds a loose cache, inside that temporary directory.
The helper removes the directory at exit. Generated traces/logs stay in
`build/havok-live/`. Keep caches and decompiles out of source control.

### Mapping and replay

- 31 IDs checked against v13/CSV, seven RTTI tables, two slots. Ghidra and
  `objdump` show 63820 + 0x2C5 calls 65209; WineDbg stopped at `0x140c42590`
  with return `0x140bdd52a`. The reads at RVA `0xc42935` and the subsequent
  +4 destination load **X then Y**, without swapping. The query searches Y
  and interpolates X. This corrects the loader-swap assumption in HKSK's
  older notes for this build. [Replay](Replay/Program.cs) uses HKSK for file
  I/O and sampling, cross-checked against [RuntimeSpeed](Replay/RuntimeSpeed.cs) for the engine's
  midpoint search and float interpolation, preserving duplicated end points.
- Vanilla breakpoints: 63823 at `0x140bdd870`, return `0x140bbba90`, then
  `0x140bbba95` after storing the result to modifier +0x5C. Caller frame
  `0x140aef28a`. WineDbg needs an explicit `int*` for the nonzero-goal
  condition. Worker stops can be skipped or repeated. Pair by stack and
  modifier; recheck RDI context and exact input bytes. Six idle and 16
  moving samples matched the inverse calculation exactly. All 22 differed
  from `SampleForward`. Captured positions lack simulation timestamps.
- The wrapper at graph +0x30 had vtable 232870, embedded character +0xC0,
  graph backlink +0x208 and holder +0x210. Verified graph table 220287,
  actor tables 207886/208040, ACHR type, player singleton 403521 and player
  form 14. With camera 400802 in first person, both `FirstPerson` and
  `DefaultMale` ran for the player. Mikael (0001A671) shared `DefaultMale`.
  Multiple moving NPCs shared `DefaultFemale`. Resolve graph and actor
  independently of camera view. The ESM check only names placements in the inn.

### Native actor-local preview and cold load

SKSE logged `HavokLiveEditor.dll` loaded correctly. At `kDataLoaded` the
[plugin](../native/plugin.cpp) validates all three manager pointers and
the speed vtable before replacing slot 1. It calls the original, checks
the graph/holder and gate, and requires exact agreement with the source
segment before substituting a result. The manager's arrays stay shared.
The `HLE1` mapped file is a disposable x64 probe: immutable edit payload,
phase 0 baseline / 1 preview / 2 undo, 8,192 bounded pointer-free samples
with individual ready flags. The [driver](preview.py) publishes while
WineDbg has the process stopped. It checks the stored result separately
and ignores duplicate stops for an already counted sequence (seen on the
first cold run). No persistent identities across rebuilds. The guard stops
capture on a load/new game or buffer exhaustion.

Stock `DefaultFemale`, state 0, heading 0 (including wrap above 0.90000015),
zero-based point 3: **X 76 → 70**, Y unchanged at 46.115784. Default target
is the first eligible stock NPC; `--actor 000D7505` requests Saadia. NPC
movement varies; a bounded run with insufficient controls fails the check.
`plugin.log` and `preview.jsonl`:

| Phase | Reference | Goal | Engine | Stored |
|---|---|---:|---:|---:|
| Before | Saadia 000D7505 | 47.662605 | 76.343407 | 76.343407 |
| Preview | Saadia 000D7505 | 47.662605 | 76.343407 | 70.801292 |
| Same-curve control | 0001A699 | 47.662601 | 76.343407 | 76.343407 |
| Undo | Saadia 000D7505 | 43.264919 | 74.563362 | 74.563362 |

Replay `--preview 000D7505 build/havok-live/preview.jsonl` after the Data
argument: 2,440 rows, 13 edited, seven affected-segment controls on two
other NPCs, one matching undo. Every effective result agreed exactly;
changing a control in a test copy correctly failed replay. `--cold` starts
a new process with a read-back-verified HKSK export and phase 0 throughout.
`cold.log` and `cold.jsonl`: 2,186 rows, 11 affected queries across 000D7505,
0001A66E and 0001A699. Two debugger-confirmed goals near 40.8261 returned
69.21599. Both traces had contiguous sequences, zero drops and zero maximum
baseline error. Disk export affects **all** users of the curve. Confirmed
no game/debug processes, temporary INI, saves or sandbox remained. Both
LLM services retained their PIDs.

### HKSK correction — 2026-12-23

HKSK `Sample` now searches Y and returns X; use `SampleForward` for existing
X → Y reconstruction comparisons. All 31 focused tests passed with the
extracted animation corpus and masters, including byte-exact round-trip,
the original forward rebuild score and the live point-edit regression.
Replayed all four traces through HKSK: 4,648 queries, maximum error zero.

### Motion and movement sources

2026-12-23, same 1.7.104.0 PE, SKSE 2.3.1 Debug, CommonLib NG v22.3.0.
HKSK `4a898eb` is pushed and GitHub-verified. After the build above:

```bash
python3 HavokLiveEditor/research/motion.py
python3 HavokLiveEditor/research/animdata.py
python3 HavokLiveEditor/research/animdata.py --compare
```

The first two commands use **separate disposable games**. NPC schedules vary.
`--compare` is offline, joining the stock project/state across captures, not
pairing frames across processes. `Replay <Data> --motion DefaultFemale MT_WalkForward`
reads the shipped animation BSA through HKSK. `Replay <Data> --movt` reads the
five masters; pass extra plugin paths in load order to inspect overrides by
FormKey. This is not automatic mod profile discovery. Each probe checks the
[ledger](ae-1.7.104.tsv); latest: **65 IDs, 14 RTTI tables, 9 dispatch slots**.
Ghidra and disassembly agree on the following paths. Only the stated stops
and data observations have runtime evidence.

#### From speed query to generated blend

- [HLE3](../native/motion.cpp) supersedes HLE1 and the update-only HLE2.
  Graph slot 5 (220287 → 58329) brackets the original update and pairs exactly
  one nested query with its timestep, position, `SpeedSampled` before/after
  and active template/clone list. A graph token is address equality within
  the cell only. Require consecutive update numbers, matching actor/project,
  state and variable, not adjacent global sample numbers. The blender slot
  0x17 hook publishes track 1 once for the matching clone at zero time offset.
- WineDbg: `0x140b01a8f` inside 59522, caller `0x140acc009`, then the plugin's
  `graphUpdate` (`motion-check.log`); `0x140bcf295` is just after graph update
  in 63587. `motion-generate.log`: 59528 at `0x140b01df0`, caller `0x140acf9f5`.
  The generator passes its output to 60039. For flag 0x10, 59534/59535 use
  parameter +0x4C, child knots +0x40, end weight +0x90, count +0x94 and indices
  +0x98/+0x9A. 60040 returns 1−weight and weight for these two children.
- `motion.jsonl` and `motion-report.json`: 2,022 complete queries, four edits
  on Saadia only, Hulda as affected-segment control, two undo hits. Replay
  checked effective results and stock queries, max error zero. In third person
  query 279 (goal 37.493618) changed 71.655029 → 68.722069. On the next
  update of the same graph (287), `MT_ForwardBlend` consumed 68.722069:
  **0.814954** upper weight vs **0.854477** calculated for stock. This also
  held during generation. Undo 1772 → 1780: 79.873962, weight 0.965231.
  At generation the parameter was already the new query's value, 62.328186
  for 287, but the weight still reflected 279. In all 132 captured forward
  outputs weight matched the update, parameter matched the post-update
  variable (114 changed). A sampler hit alone need not have an active ladder.
- `MT_WalkForwardSlow` and `MT_WalkForward` share **animdata key 1100**,
  93.4308 units over 1.13333 s, playback 0.1 and 1.0. Both observed bindings
  also happened to be 1100. Resolve by project and clip name, then cache key.
  `walk-comparison.json` has nine continuous non-wrapping pairs. At 287,
  graph dt 0.158944 s, local advances ≈0.058055 s each, each implies ≈4.786
  units on the authored curve. Do not multiply synchronized time by playback
  again or add the two distances. Havok extracted translation was **zero**
  on both clips and on the generated forward blend, actor travel **6.302077**
  units. The clip animations had null extracted reference frames, consistent
  with 59253 → 59274 and 59257. This is one directional sub-blend, not a
  measurement of foot slip, final pose, or a causal change in capsule speed.

#### MOVT and the animation-driven path

- `animdata.log` / `animdata.json`: WineDbg stopped at `0x140bbba95`.
  DefaultFemale root graph initial values included `iState_NPCDefault = 0`.
  MOVT loader 195269 slot 6 → 23724; in `TESDataHandler` (400269) form array
  0x7F, form **0003580D** had `MNAM` (+0x20) `NPCDefault`, EDID in Skyrim.esm
  `NPC_Default_MT`. All eight `SPED` floats (+0x28) matched the master:
  left 80.09/370, right 79.75/370, forward **80.1/370**, back 71.93/205.25
  (walk/run). These are directional settings, not the instantaneous goal.
  The join by name does not prove which controller selected that record.
- `MovementTweenerAgentAnimationDriven` secondary table 208584 slot 3 → 42246
  calls 32703. After 63373 collects active clips, 32573 resolves the project
  and clip via 401553. The runtime signed index at clip entry +4 selects a
  0x28-byte movement block. Translation 32578 → 32582 is sampled at local
  time minus step × rate and at local time. At **`0x14054898f`** (return
  `0x1407aaf54`), the two vectors are at RSP+0x60 and +0x30. The code
  subtracts and weights them; rotation has its own 32579 → 32583 path.
  Translation times follow the XYZ vectors as half floats decoded by 76218.
- Saadia `Chair_RightExit`: authored key **485**, live dense index **440**.
  End X 52.088, duration 1.33333 → **1.3330078125** live. At t=dt=0.1861111,
  rate and weight 1, translation went from zero to X 7.272392. HKSK key
  replay with the observed half time gave <0.000001 units error. An earlier
  run observed X 14.544785 → 21.817179. End distance/runtime duration gives
  39.075541, consistent with the separate sampler stop at 39.075542 on the
  same actor. The earlier 47.662605 also equals `Chair_FrontExit` travel over
  one second; the old query trace does not identify that clip conclusively.

#### View, refresh and failed probes

`motion.log` confirmed SKSE tasks at 50796 (`0x1408f8f40`), 50790
(`0x1408f8de0`) and 40255 (`0x140739a40`, player, false). Camera state
pointer matched first → third → first. Both player graphs continued updating.
The same wrapper/graph/value tuples remained after `QueueNiNodeUpdate`; a
model refresh is not proof of graph replacement. The first debugger scan
lost the next stop when deleting the current breakpoint; setting its condition
to zero worked. The initial 4,389-query run missed undo by requiring three
edits in a short window; the driver now retains the entire trial and requires
generation, a control and generated undo. A front-exit-only probe missed the
female right exit; the probe accepts stock single-key chair exits. Debug
processes, INI and sandbox cleared; LLM PIDs remained 2871042/2873865.

### Controlled player walk

2026-12-23, same pinned 1.7.104.0 PE, SKSE 2.3.1 Debug. The expanded ledger
passed v13/CSV/PE checks (88 IDs, 19 RTTI tables, 11 dispatch slots); WineDbg
also checked all 11 slots before the plugin installed its hooks. From the
workspace root after the build above:

```bash
export DOTNET_ROOT="$HOME/.dotnet"
python3 HavokLiveEditor/research/walk.py
python3 HavokLiveEditor/research/walk.py --offline
```

The [driver](walk.py) uses the isolated `QASmoke` cell, third person, one
straight walk. It writes the input vector (0, 0.74) and clears the running
byte at a verified stop in the disposable game. It does not send desktop
input. The mapped preview changes `DefaultMale`/0/0 point 3 X **76 → 70**
for player 14 only. Undo is phase 2. `walk.log` is the debugger log;
`walk-input.json`, `walk.jsonl` and `walk-report.json` are under
`build/havok-live/`. The offline command reruns HKSK and measurement checks.

**Controller path.** Cross-checked the Ghidra scripts' output with raw
instructions. Live stops, not just vtable matches:

- `0x1406ae3e0` (37943), return `0x1406ae70b` in 37944: RCX player, RDX
  MOVT `0003580D` (`NPCDefault`). 37944 queries the active graph via
  32711 → 63599 and resolves the name via 23727. 25305 checks the race's
  entries at +0x448, stride 0x38, for a matching MOVT before falling back to
  SPED. No matching override on the observed `00013746` race. 37943 applies
  further actor factors. `player-inspect.log` also caught 38019 calling 37944
  from the graph update callback. The refresh path stores the result through
  39601 → 39734 at high process +0xF0. Do not equate an edited MOVT with a
  refreshed process cache.
- `0x1407a40ea` in 41996, agent table 208383 slot 2. The provider at
  `agent−8` pointed to player +0xC0, table 208052 slot 8 → 38029.
  39555 copies limits from high process +0xF8. They matched the stack at
  RBP−0x40. Forward walk/run: **80.1/370** in MOVT and **82.503/352.766**
  cached. 42349 maps 0.74 between (0.7,0.5) and (0.9,0.9) to 0.58.
  42343 selects 90921 (walk) or 90922 (run); 91799 bounds directional
  speed. At `0x1407a489b` the output at `[RSI+8]` held angle 0 at +8 and
  **47.851742** at +0xC. `Speed` goal **46.458004**, heading 0, state 0.
  Both ratios (cached walk/base and request/goal) were 1.03. This does not
  identify the normalization site. High-process pathing vectors stayed zero
  on this controls-driven walk.
- The first scan's nested WineDbg condition dereferenced a null startup
  holder. An unfiltered scan then exhausted its stop budget on ownerless
  graphs. Filter the low word and verify the full holder before following
  any pointer. The third-person wrapper's 99 bone entries at +0x160 included
  `NPC L Foot [Lft ]` and `NPC R Foot [Rft ]` at indices 8 and 11. Resolve
  by name, verify NiNode table 237098 and read world translation at +0xA0.

**Results.** Each steady window contains 17 consecutive graph intervals
(3.16389 simulation seconds), after the propagation delay. Clip rate is local
seconds per simulation second, including forward wraps. Animdata speed uses
the observed synchronized clock and the single key of block 1100 (93.448
units in 1.13333 s); it is an authored-distance estimate, not the controller.

| Phase / global sequences | Blend X | Walk weight | Clip rate | Animdata speed | World speed | Low-foot speed |
|---|---:|---:|---:|---:|---:|---:|
| Stock 20–54 | 76.07408 | 0.91403 | 0.56377 | 46.4853 | 47.85183 | 3.31 |
| Preview 66–100 | 70.17285 | 0.83450 | 0.40169 | 33.1212 | 47.85166 | 15.28 |
| Undo 110–144 | 76.07408 | 0.91403 | 0.56377 | 46.4854 | 47.85166 | 2.59 |

Query 56 changed the variable, 58 the weight, 60 the local advance
(0.104925 → 0.074759 s). Undo followed the same order at 102/104/106.
Playback slowed **28.75%** at unchanged input and virtually identical world
speed. The first-person graph continued to return stock during all 23 edited
third-person queries. Replay: 148 rows, 23 undo hits, zero maximum error.
The NPC regression replay also passed (2,022 rows). Offline negative checks
rejected a changed first-person sample, obstructed travel and a graph-step gap.

Low-foot speed is median horizontal world speed of a foot whose two endpoint
heights are ≤8 units above actor Z (13/13/12 intervals). Varying the cutoff
from 7.5 to 8.5 gave 2.56–3.38 / 14.96–16.45 / 2.48–2.62. This is a drift
proxy, not contact detection. Feet were read at the following input stop;
the debugger slowed updates to about 5.4 Hz. Both LLM service PIDs stayed
unchanged. No debug process, temporary INI or sandbox remained.

### Free-running walk and inspector

The HLE4 probe samples without debugger stops during the walk. Modes 1–3:

```bash
python3 HavokLiveEditor/research/contact.py
python3 HavokLiveEditor/research/inspector.py --smoke
python3 HavokLiveEditor/research/inspector.py
```

In the disposable game, 208383 slot 2 brackets the movement handler. The
player event sink (208044 slot 1 → 37997) records `FootLeft` / `FootRight`.
The following graph update reads the prior pose. At about 60 Hz the median
horizontal foot speed 150–450 ms after a footfall was 1.17 → 13.73 → 1.18
at 0.74 and 1.89 → 10.17 → 1.94 at 0.71. The two captures replayed 3,268
queries with zero error. IK hits stayed set and planted flags stayed clear;
this measures drift in a hypothesized stance window, not physical contact.

The DX11 Present hook draws ImGui from published snapshots. Smoke exercised
preview, point adjustment, undo and reset: 539 draws, 1,086 queries, zero
replay error. The [inspector audit](../docs/locomotion-inspector.md) works
through [frame 182](../screenshots/2026-12-23-live-inspector.png) using
`inspector-smoke.json` and `inspector-smoke.jsonl`. Preserve this pair if
repeating the smoke command, which writes the same names.

`python3 HavokLiveEditor/research/actors.py` (mode 4) samples the inn.
Independently read `ProcessLists` (400315), high process array at +0x30,
indexed via +0x90 (41290), checking handle generation, index and occupancy
against 400622 as in 12332. Player plus six NPCs, zero unresolved handles at
both stops. 7,412 queries from eight graphs matched exactly. NPC event
sink 207890 slot 1 also dispatches to 37997. Some graph steps alternated
very short and 250 ms intervals; use accumulated path/time, not the peak
single-step ratio. The panel now accumulates at least 0.5 s. A high-process
roster in one cell cannot establish coverage of the animation set inventory.

### All-project engine checks

AE 1.7.104.0, SKSE 2.3.1 Debug, 110 ledger IDs, 24 RTTI tables, 14 dispatch
slots. The [project driver](projects.py) extracts the stock animation BSA
into a temporary directory, opens every set project through HKSK and checks
exact agreement with the cached actor and SpeedData inventories. Output:
`build/havok-live/projects.{json,bin,log}` and `project-report.json`.

```bash
export DOTNET_ROOT="$HOME/.dotnet"
bash HavokLiveEditor/build.sh
python3 HavokLiveEditor/research/projects.py
python3 HavokLiveEditor/research/projects.py --offline
python3 HavokLiveEditor/research/creatures.py
python3 HavokLiveEditor/research/creatures.py --offline
```

Mode 5 runs once at data load, before installing gameplay hooks. The native
[probe](../native/projects.cpp) supplies the four fields read by 63823
(context → character → graph → owner → interned name), never a live actor.
69161/69192 intern/release the strings. WineDbg verified `measureProjects`
calling 63823 at `0x140bdd870`, 32578 at `0x14053ff70` and 32579 at
`0x14053ffc0`, followed by the normal modifier at `0x140bbba20`. 32573
resolves names through 32611 and returns a borrowed clip/block pair. Consume
it immediately. No cache patches in this mode.

* 49 projects, 990 sets, 88 state entries including two empty Falmer entries,
  1,634 headings, 18,302 points. Test zero, every knot and segment midpoint,
  above the tail, the next float after each heading, wrap and state misses.
  **41,643** queries matched exactly, 38,001 different from the goal. Identity
  alone cannot prove lookup success for the three all-pass-through sweeps.
* All 6,725 authored movement keys had a clip. 10,356 project/clip/key lookups
  and 111,877 paired translation/rotation evaluations, including the origin,
  quarter points, midpoint, end and beyond the last key. Three human projects
  each have two case variants of `CrossBow_IdleHeld` with different keys but
  identical stationary motion; the result alone cannot distinguish the keys.
  Cache times were rounded through float32 to binary16. Max Euclidean errors:
  **0.000244141 units** and **1.666e−7** in quaternion components. Initial
  comparison failed on identity: engine WXYZ, cache XYZW. 70836 at `0x140ef8b30`
  corrects the interpolation fraction symmetrically before normalizing the
  linear quaternion blend; see `rotation()` for the PE constants and formula.

### Live project coverage

[Measurements and caveats](../docs/creature-measurements.md) ·
[49-row table](../docs/creature-table.md). Mode 6 maps non-templated NPC
bases through the winning races' sex-specific behavior file stems in the
five masters. The runtime resolves the master and local ID, verifies the
NPC table 195816 and uses 13723 on an SKSE task to make temporary references
in the disposable cell. The first placement stop caught unrelated startup
work. Setting it after the 50796 camera stop verified `0x1401bc1c0` via
`TESDataHandler::CreateReferenceAtLocation` → `spawnCreatures` →
`motion::runCommand(1)` in `creatures-1.log`. Require the actual reference
and observed project, not just the predicted race. FF IDs repeat across
sessions. No handle or graph address is valid in the next run.

Six QASmoke sessions: 47 placements plus the two player projects. All 49
had advancing clip clocks and consecutive position samples. 42,032 updates
including repeated player controls, 33,229 real queries; max replay error 0.
Every query matched the post-update graph variable. Updates without a query
use a separate gate marker (2), and are decoded without any speed fields.
The captured clip is the first readable active clip, not necessarily dominant.
`creature-report.json` keeps interval counts, travel, state misses, observed
clips and non-wrapping local-clock estimates. Each clip estimate uses that
clip's own motion; never sum these as a prediction of capsule movement.

```bash
# Requires the main run and the controlled walk baseline.
python3 HavokLiveEditor/research/contact.py --input 0.74
python3 HavokLiveEditor/research/creatures.py --controls
python3 HavokLiveEditor/research/creatures.py --offline --controls
```

Follow-ups: 2,667 extra queries, zero replay error, positive goals in all
41 sampler projects across the trials. The other eight issued no queries.
Use `--batch N` (1–6) to repeat a group; then rerun the full `--offline`
analysis before checking controls. NPC behavior varies. Keep raw batches
(`creatures-{1..6,inn,water}.json`), `contact-74.jsonl` and `projects.json`
together. `--offline` regenerates `creature-table.md` in `build/havok-live/`.
Negative checks rejected an altered speed, truncated and extended result
streams and discontinuous graph steps. Inspector regression after the new
hooks passed all six commands, 539 draws, 1,086 queries, zero replay error.

### Actor selection and live movement limits

2026-12-24, same 1.7.104.0 PE and SKSE Debug. **112 IDs, 25 RTTI tables,
15 dispatch slots**. [UI guide](../docs/locomotion-inspector.md#select-an-actor-and-tune-movement).
HLE7 supersedes HLE4: HLE5 appended one actor point edit per sample, HLE6
added controller reads, HLE7 stores eight independent scale factors in
thousandths. See [layout](preview.py) and [provider](../native/movement.cpp).
Mode 4 browses the inn; mode 7 places one group as in mode 6 and opens Actors.
Both keep no-query updates. Choose an actor by reference, project and graph.
The controller is actor-scoped and can serve multiple graphs.

```bash
export DOTNET_ROOT="$HOME/.dotnet"
bash HavokLiveEditor/build.sh
python3 HavokLiveEditor/research/actors.py --creatures 1 --smoke
python3 HavokLiveEditor/research/inspector.py --movt-smoke
for n in {1..6}; do
  python3 HavokLiveEditor/research/actors.py --creatures "$n" --movt-smoke --gallery || break
done
python3 HavokLiveEditor/research/gallery.py --out build/havok-live/controls
```

`--smoke` tests Enter, switching, pinning, closing and reopening via an
ImGui mouse click. Graph preview checks stock interpolation before replacing
a result. HKSK independently replays the edited point and bystanders.
`hle-curves.bin` contains 1,634 direction records and 539 comparison clip
names from the eight projects without a sampler. Only query rows enter
the replay JSONL; graph-only updates are retained in the companion JSON.

**Movement provider.** Character table 207898 (`0x141923d38`) and player
table 208052 at actor +0xC0 both dispatch slot 8 to 38029. Ghidra and raw
instructions: 90926 calls `[vtable+0x40]` with an output buffer on the stack
and checks AL at `0x1411d6afd`. WineDbg `movt-creature-cache.log` stopped
at `0x1406b58b0` after 39555 returned success. The caller was 90926;
RBX was the provider of Flame Atronach FF000805. RDI and high process
+0xF8 matched in all four directions: 112.5/500, `AtronachFlameDefault`.
The earlier placement reads (`movt-creature-probe.log`) did not yet have a
named high-process type. A read is eligible only when the original succeeds,
the separate output matches the cached MaxSpeeds and the name resolves.
The first install timed out: `movt-start2.log` found **109** runtime entries
including two named `DefaultSpider_MT`. Filter by the engine's MNAM lookup
(23727), not array order. The creature driver now checks plugin status at
the first query before resuming the trial.

After the original call, a matching actor and MOVT get an adjusted copy.
The speed provider's rotation fields, the process cache and the shared MOVT
stay untouched. Publishing a new immutable scale vector affects the next
eligible read. Long gaps between reads occurred in combat. The first slow
sweep only caught four actors in group one; short repeated windows catch
more of the early activity. Each trial alternates all eight fields at 75%,
forward walk alone at 74.9%, then stock. `gallery.py` joins each image
with its graph update and controller trace, checks all returned pairs and
requires a subsequent unedited read before reporting verified. The UI
draw counter is a correlation marker, not a simulation timestamp.

**Gallery result.** [All 49 full frames and controller values](../screenshots/2026-12-24-actor-controls/README.md)
passed. Six QASmoke runs: 138,786 named controller reads including 72,930
bystander or other-type controls. All 7,015 speed queries matched HKSK
exactly. All 49 pictured revisions changed only forward walk, including
the eight projects with no speed sampler. Each pictured edit was followed
by an unedited read with the same original values. The last *repeat* on
deer and draugr lacked a subsequent stock read; the pictured cycles had it.
Player views share the same controller. This tests live limits, not steady
movement or physical contact on 49 rigs. A negative replay rejected a
modified bystander. `actors-{1..6}-movt-gallery.{log,json,jsonl}` and
matching image folders are in `build/havok-live/`.

The controlled player walk (`inspector-movt`) measured request
47.8517 → 35.8888 → 47.8517 and world XY **47.8525 → 35.8888 → 47.8526**
u/s with all limits at 75% during preview. The cached walk limit remained
82.503. All 1,086 speed queries replayed exactly. Contrast the SpeedData-only
edit above, which changed the clip clock at essentially constant world speed.
The navigation regression passed, including Flame Atronach reference speed
0 → 0.5 → follow. The final navigation run did not hit a moving curve
segment; the previous group-one run verified a stored Frost Atronach change,
102 bystander/state controls and stock after reset.

### Graphical SpeedData write-back

2026-12-24, 1.7.104.0 Steam x64, SKSE 2.3.1 Debug, same 112 IDs, 25 RTTI
tables and 15 dispatch slots. [Controls and rollback](../docs/locomotion-inspector.md#edit-and-save-a-creature-curve).
The following checks use disposable output directories:

```bash
export DOTNET_ROOT="$HOME/.dotnet"
bash HavokLiveEditor/build.sh
python3 HavokLiveEditor/research/test_speed_write.py -v
python3 HavokLiveEditor/research/actors.py --curve-smoke --screenshot
```

HLE8 appends a saved revision per query and a 452-byte save mailbox to
HLE7. `actors.py` starts the writer off the game thread. The UI publishes
one point, identified by project/state/heading ordinal/heading/point, old
X, fixed Y, new X and expected revision. The helper verifies the current
file and snapshot hashes. [SpeedPatch.cs](Replay/SpeedPatch.cs) compares
HKSK serializations, applies only the changed bytes in a single X word to
the original input, reparses it and checks the curve at its knots. The
writer verifies a sibling temporary file and creates or replaces the
destination atomically. History in `build/havok-live/speed-history/`
contains `0.bin` (original), then `N.bin` and `N.json` per save. Keep
these local, alongside the trace. `Replay --cache` uses the session's
original image for the game sample and the numbered images for effective
returns; actor-local changes layer over the last saved revision.

The archive-only horse patch changed bytes 135920 and 135921 of 162527.
The three file tests passed, including a second edit to `WolfProject`
state 100 heading 0.05, rollback in reverse order, a mixed-case existing
file with a noncanonical newline, bad point and stale revision rejection,
external changes and an interrupted replacement. An initial empty test
folder lacked `Data`; the writer now creates the parent chain.

The controlled trial places two `EncHorseGrey` references. With mode 7
and test key 2433 only, the query hook calls 63823 again using the real
horse context and the forward request from `creatures-5.json` sequence
2433 (state 60, heading 0, goal 277.073914). This replaces the test input,
not the stored result. Both local and cold trials use this fixture.
Interactive sessions use actual gameplay inputs. The edit is a vertical
drag on point 12, X 275.5 → 270 at fixed Y 268.222778. The local preview
changed `HorseSpeedSampled` (variable 53) on one horse only. Undo/redo
restored/reapplied the changed output. The Save button published shared
revision 1 after the helper acknowledged it. The next fresh process used
the saved loose file with no edit or revision overlay. Both horses stored
**278.685730** instead of **282.976318**. The first run had 321 shared
and 56 cold graph writes; 2,588 + 560 queries replayed exactly.

The [final run with the state/heading picker](../screenshots/2026-12-24-horse-curve.png)
also cancelled an initial drag to 273, verified stock on both graphs, then
dragged to 270, undid, redid and saved. **327 shared and 51 cold graph
writes**, 29 local hits, 626 bystander/state controls, **2,621 + 555
queries with zero replay error**. WineDbg stopped at `SKSE64_Initialize`
(`skse64.cpp:173`), `SkyrimSE.exe.unpacked+0xbdd870` (63823) and the
end-of-trial camera switch. Logs and traces: `build/havok-live/curve-{edit,cold}.{log,json,jsonl}`.
Both processes ended, the temporary INI and sandbox cleared, the installed
Data folder still had no loose SpeedData, and both local model PIDs were unchanged.

### Moving horse verification

2026-12-24, same 1.7.104.0 PE, SKSE 2.3.1 Debug. **113 IDs, 25 RTTI
tables, 15 dispatch slots**. [Frames and interpretation](../docs/creature-measurements.md#horseproject-forward-trot).

```bash
export DOTNET_ROOT="$HOME/.dotnet"
bash HavokLiveEditor/build.sh
python3 HavokLiveEditor/research/horse.py --stock
python3 HavokLiveEditor/research/horse.py
# Replay an archived pair, without launching the game:
python3 HavokLiveEditor/research/horse.py --offline --stock --trial 9
python3 HavokLiveEditor/research/horse.py --offline --trial 8
```

Mode 7, key **2434**: pace `EncHorseGrey` toward `EncChicken` on an
SKSE task after 151 draws. No query substitution or save mailbox. In both
conditions the actor-only MOVT hook returns 250.22 instead of 125.11 for
forward walk on 0001CF24; run stays 450. This reaches the desired segment
using Skyrim's own controller. `--stock` means stock **SpeedData**. The
other trial drags point 12 down 55 fine pixels, 275.5 → 270. The temporary
INI sets `bAnimInterpEnable=0` and `fMaxFrameCounterDifferenceToConsiderVisible=100000.0`;
reject any interval >35 ms in the measured window.

**Path evidence.** v13 and CSV agree on 37893, RVA 0x6a9950. Ghidra
`1406a9950.c` and `objdump` show actor RCX, target RDX (position +0x54,
cell +0x60) and fraction XMM2 checked against [0,1]. `horse-6.log`:
WineDbg stopped at `SkyrimSE.exe.unpacked+0x6a9950`, caller
`RE::Actor::StartPathToReference` (`Actor.h:985`, 0.600000) from
`startCourse`; both reference IDs matched the roster. Use `--stop-path`
to check the call separately from the timed trials. The path result is
stored in the otherwise unused contact `distance` field in this test.

**Failed probes.** In trial 1 placement snapped the horse and mudcrab
together and the horse idled. In trial 2 a conditional stop on 63823 at
state 60 verified the 53-entry skeleton, but resuming stopped one byte
past the breakpoint; discarded the run. Trials 3–5 (wolf, hagraven,
mudcrab) gave attack transitions or idle, no useful steady segment.
Trials 6–7 paced the horse with unmodified controller limits at fractions
0.6 and 1.0; it walked near 125 and graph timesteps reached 0.25 s.

**Live ladder.** `ForwardLocomotionBlend_Horse` uses nested steering
blends. Read the central active clip on each of the two speed rungs.
For each three-update sequence, the first effective return must match
`HorseSpeedSampled` variable 53. The next update's parameter must match
that return, with upper weight `(X - 214) / (303.906006 - 214)` retained at
generation. The third update advances both 0.6 s loops (binding 41) at
`1 / ((1-w)/0.704 + w/1.0)` within 0.000017× observed error. The
[analysis](horse.py) checks uninterrupted steps, real heading 0, goals
249–251, both foot events, no disk revisions, identity of the edited point
and measured XY travel. Corrupting the weight, step or parameter failed validation.

| Trial | Curve | Global seq | Intervals | Fast weight | Clock | XY u/s | Low hoof u/s |
|---|---|---|---:|---:|---:|---:|---:|
| 8 | Preview | 800–1225 | 105 | .42818 | .80617 | 249.88 | 24.67 |
| 9 | Stock | 737–1157 | 104 | .46771 | .81712 | 250.21 | 23.97 |
| 10 | Stock | 749–1153 | 100 | .46353 | .81597 | 249.86 | 21.82 |
| 11 | Preview | 749–1173 | 105 | .42661 | .80575 | 249.78 | 23.48 |

All **10,872** queries replayed exactly; 110 changed per preview run.
Stock weights calculated on the preview runs' exact goals would be
.46386 and .46209. Artifacts: `build/havok-live/horse-{8..11}.{log,json,jsonl,png}`
and `horse-N-report.json`. Sessions ended, sandbox and INI cleared, both
local model PIDs retained. No loose SpeedData written.

**Contact limitation.** `horse-2.log` showed stock skeleton hoof slots
35–38 aliasing `NPC Root [Root]`. Slots 31–34 are real phalanx NiNodes
(237098). Project the four `skeleton.hkx` reference-pose offsets through
their live world transforms; the next graph update reads the prior pose.
For this key the pose arrays hold front L/R then rear L/R, not IK hits.
Report median horizontal speed when both endpoints are below 5.5 front,
7 rear relative to actor Z. `FootFront` and `FootBack` confirm gait, not
left/right planted intervals. Lowering both cutoffs by 0.25 changes the
first comparison from 23.97 → 24.67 to 23.84 → 21.78. No robust improvement.

### Creature stance survey

2026-12-24, Skyrim 1.7.104.0 unpacked PE, SKSE 2.3.1 Debug. The same 113
AE IDs, 25 RTTI checks and 15 dispatch slots were verified before each run.
HLE9 appends ten 1,152-byte rig descriptions and 8,192 104-byte support
frames to the HLE8 layout; the plugin checks magic and size before mapping.
Mode 7, key **2435**, uses the same 37893 path call, 58329 graph updates
and 237098 NiNode check as the horse. No new address assumptions.
The build with the stance display used DLL SHA-256
`b39c786e9ac7954d8e10bd068471ded4fa502ade8f77106b4e8f5144ffaba7d1`.

```bash
# Workspace root. The Win32 Mopper codec needs the workspace Wine environment.
source ./native-env.sh
bash HavokLiveEditor/build.sh
python3 HavokLiveEditor/research/stance.py --extract
python3 HavokLiveEditor/research/test_stance.py
# Live courses, sequentially, with the desktop display:
python3 HavokLiveEditor/research/stride_course.py
python3 HavokLiveEditor/research/stride_course.py --single BearProject
python3 HavokLiveEditor/research/stance_live.py stride-{1..12} stride-BearProject
python3 HavokLiveEditor/research/stride_course.py --single DogProject --pair 30 4
python3 HavokLiveEditor/research/stride_course.py --single DogProject --pair 30 4 --repeat
python3 HavokLiveEditor/research/stance_live.py --pairs
```

`--extract` runs Replay against the stock animation archive. `--rigs`
resolves skeletons and sampler ladders. `--strides` decodes 124 animation
slots using HKFBX/Mopper or raw samples, applies the track binding and
composes transforms up the skeleton. Character binding indices are not
necessarily animation-data cache keys (horse trot: 41 vs 79). The filter
selects named straight-forward ladders plus explicit ground/reference clips;
this is not an exhaustive animation inventory. Outputs under `build/havok-live/`:
`stride-rigs.json`, `stride-curves.json`, `strides.jsonl`, `stance.json`.
Run `stance.py` without `--extract` to refit those inputs. Requires NumPy.

**Contact model.** [Markers](stride_course.py) are left/right pairs per rig,
including six- and eight-legged creatures. The [detector](stance.py) treats
the clip as cyclic, retaining separate steps through phase zero. Both
endpoints must be low relative to the limb's own lift, and the limb must
retract in model Y. Reject flat or discontinuous tracks, brief contacts,
and intervals without enough horizontal travel. Check 12%, 18% and 24%
of lift independently. A stable clip requires every limb to pass all
three, matching step counts and phase centers within 0.1 cycles. The HUD
uses the middle threshold at 128 bins/loop on synchronized same-binding
forward pairs. Partial detections stay in the report.

**Curve fit.** Only consider an interior forward point where the stock
response matches a unique synchronized segment at `X - 0.0404` within
0.02 u/s. Both children must use the same animation with different rates.
Minimize the worst-case change in mean per-limb XY slip over the three
contact definitions. Assume nominal scale and forward travel Y at the goal;
vary the blended cycle duration. Search steps of 0.1 within both neighboring
points and the rung, limiting X changes to 8% or 10 units and duration
changes to 6%. Require gain above 1% of baseline slip and 0.1% of goal at
every threshold. All 48 candidates passed independent in-memory
`--patch-point` readback. The launcher checks the exported curve hash;
the UI offers a reversible, graph-local **Try stance fit** until the first
save. The fit is a model prediction, not a bulk edit.

**Live survey.** `stride-1` through `stride-12` replayed 43,905 queries
exactly, including state misses. They tested marker availability, not
steady motion everywhere: AI could idle, turn or attack. A steer blender
was initially mistaken for a speed ladder in batch 1. The subsequent
forward probe requires the actual parameter to match the graph's prior
sample. The first bear probe found just the front pair: both toe and
ball slots were missing. `stride-BearProject` projected the toe through
the rest ball transform from each live ankle, recovering 4/4 for 675
poses. [Coverage](../docs/creature-stance.md) uses the first subject per
project, replacing the partial bear capture: 23,538 pose frames and 118
markers (40 direct, 78 projected). A projection does not measure articulation
below the last resolved ancestor.

**[Live validation](stance_live.py).** Each A/B condition starts a fresh
process with a same-project path target and the same requested forward
walk cap. No synthetic queries. Verify consecutive graph steps, sampled
parameter, generated weight, binding, synchronized clocks and elapsed
time. Keep straight, near-level runs of at least 1.5 cycles. Require
each limb's fore/aft and height trajectories to correlate with the HKX
phase at ≥0.85. Inside support the limb must be lower and move less than
half as fast as outside. Measure horizontal velocity on full intervals
inside each support. Average within limb, then over limbs, then over
accepted windows. Compare at matched state, point, goal, binding and
world speeds within 1%. A model win requires at least 1% less measured
slip at every threshold. `--pairs` emits `stance-pairs.json` for captured
stock and preview pairs. Other invocations write `stance-live.json`.

Replaying `horse-{8..11}` now checks each of the four hoof trajectories.
Trials 8, 9 and 11 passed (minimum correlation 0.967). Trial 10's single
step at 382 u/s failed the continuity gate. The original 275.5 → 270 edit
remains inconclusive. The old height-only medians and phase-window means
are distinct metrics.

### AnimationData editor — first movement replay

2026-12-24, 1.7.104.0, SKSE 2.3.1 Debug, HLEA trial 2436. First build
`2158849a814b06cadae44c3203c6139338422b35ab4c4d18dcc1a68bb30e23c7`,
Replay `ab353f29eb00df6e555bc4bd5893d14adfc7b0a6d148bd13f0d3e4a679873663`.
117 IDs, 26 RTTI tables, 16 dispatch slots. Character +0x38 table 207892 slot 1
→ 38048 → 32901 → 63362. The initial WineDbg stop at 38048 had an engine
caller (+0x7d7b7f), not proof of our replay. The HLEB run below checks the
event name and task stack. On the SKSE task queue, send the horse graph's
`attackStart_Attack2` event to two sandbox references. This exercises an input
to the graph, not IDLE selection. The animation-driven step calls 32703 at
42246+0xff, then 32573 at 32703+0x1e8. The scoped hook substitutes a private
translation array for just the selected actor/project/clip; no lifetime past
32703. Compare 32578 on both sides of each step with offline half-time replay.

`animation-history/582f1b6604f0444eb4f2095b2b37324d`: at 0.75 scale, 90
Attack2 samples on each horse, weighted forward deltas summed to 75.4764 vs
100.6352; after undo both 100.6369. Observed world XY 29.19 vs 38.92, then
55.98 vs 47.73; world placement and blends matter. After save and restart,
91 samples each with preview disabled, 75.4763 on both, max vector error
0.000026. The first HitFrame was received at observed clip time 0.5778 s.

### AnimationData and loaded Havok events

2026-12-24, same PE and SKSE; HLEB `0x42454c48` adds live clip snapshots
by session slot. DLL `e38695f97c9616bb678b5843a713220727dcf538772771e968adf4ec4d327cc7`;
Replay during the runs `ab353f29eb00df6e555bc4bd5893d14adfc7b0a6d148bd13f0d3e4a679873663`.
119 AE IDs, 26 RTTI tables, 16 dispatch slots. WineDbg `SKSE64_Initialize`
(`skse64.cpp:173`), then `0x1406b61a0` in SkyrimSE.exe.unpacked with
`attackStart_Attack2` from `animation::replay` (`plugin.cpp:385`) via
`SKSE::TaskInterface::Task::Run`. Ghidra + instructions: 59253 invokes
59270 for intervals and 59271 for acyclic triggers; both access +0x50
on the clip. This is static evidence. The instrumented graph update reads
the template and active clone arrays separately, uses node.behavior for
local event names, and reads bound animation tracks from the active control.
37997 reports tags independently, correlated to the latest slot for the actor.

```bash
python3 HavokLiveEditor/research/actors.py --animation-smoke --screenshot
python3 HavokLiveEditor/research/actors.py --animation-smoke --offline
python3 HavokLiveEditor/research/test_animation_write.py
```

In `build/havok-live/`, `animation-{edit,cold,event}.{log,json,jsonl}`,
`animation-report.json` and `animation-history/9342d49961d6474a9dd5afd8c9fa1464`.
Two HorseProject actors, Attack2 key 1, binding 1. Weighted Y sums 75.477
vs 100.636, undo 100.636 on both, cold 75.506 on both, max per-step error
0.000032. World displacement varied independently (including a 2.18-unit
undo interval); this is not a prediction of capsule travel. The next fresh
process changed just `HitFrame:0.566667` to `HitFrame:0.9` relative to the
cold file. Both actors still received HitFrame around 0.574 s (previous
cold 0.572 s), at the original track-0 annotation and annotation-derived
clone trigger ID 25 (0.56666666 s), absent on the template. In contrast
`returnToDefault` was template and clone ID 18, -0.008 from end, absolute
1.32533 in cache. These findings do not establish which combat predictions
consume the cached time. The actor sink is not a sender-node trace.

Independent stock archive check with the expanded read-only command
`Replay <Data> --graph-events horse Attack2` (Replay SHA-256
`9ea333a8fae4e0c49d23e2874e284febeace7538238a8fd000b6ebaf5b44d3b6`):
`meshes/actors/horse/animations/attack2.hkx` carries HitFrame;
`meshes/actors/horse/behaviors/horsebehavior.hkx` has only returnToDefault
for this clip. Four animation and three SpeedData write-back tests passed.
All game sessions ended; sandbox and temporary INI cleared. Installed Data
remained archive-only.

### Synchronized event saves

2026-12-24, Skyrim SE 1.7.104.0 unpacked, SKSE 2.3.1 Debug. HLEC
`0x43454c48`, trial 2436, 520-byte staged events with source state and label.
119 AE IDs, 26 RTTI tables, 16 dispatch slots. Each process checked the
`attackStart_Attack2` argument and plugin stack at 38048 via WineDbg.

```bash
bash HavokLiveEditor/build.sh
python3 HavokLiveEditor/research/actors.py --event-smoke --screenshot
python3 HavokLiveEditor/research/actors.py --event-smoke --offline
TMPDIR=/tmp/opencode python3 HavokLiveEditor/research/test_animation_write.py
```

In `build/havok-live/animation-history/`, first trial
`b2d3d6eba6244deb8aedb7f44e6bcb87` (DLL `7d005429cb524c7003f31d8ec4220c46567b93f55f8d78f9f58df1ded24cb1e7`,
Replay `1cbda4fe92b6ed74ce9c5744820a86f09719f5402b5c4dfbb0d145a47bbfd67c`)
received 0.90067 / 1.17267 s after both saves. Repeated after adding
shared owners and ordering matching sources first in the UI:
`de33abe3fadd42f993c078e22ffd6b8c` (DLL `a7f2c8850a37508613465425136c267b63477c46b70e86e33b95ed4250b909d0`,
Replay `81d8fea1ef8a5f9f56368bfdb51e0c7ae5129aacf1ece5259c32556b57ccfa00`).
`event-report.json` and `event-{annotation,trigger,synced}.{json,jsonl,log}`
cover three fresh processes. Times in seconds, one receipt per horse per
event per replay, both horses at the same observed clip time:

| Loaded revision | HitFrame cache / received | returnToDefault cache / received |
|---|---|---|
| Stock, before saving annotation | 0.566667 / 0.58250 | 1.32533 / 1.33333 |
| Annotation + cache, before saving trigger | 0.900 / 0.90483 | 1.32533 / 1.33100 |
| Both sources + cache | 0.900 / 0.90100 | 1.160 / 1.17300 |

`Replay --event-index` reads stock Animations BSA plus physical loose HKX.
For SE packfiles only, HKX2 object offsets and local fixups lead to the
annotation or trigger time. The writer patches the float and re-indexes
the staged bytes. Attack2: `attack2.hkx` byte 2240, track 0 and annotated
clone trigger 25 at 0.9; `horsebehavior.hkx` byte 57888, template and clone
trigger 18 still relative to end, about -0.17333 s. The offsets are fixture
checks, not lookup keys. The cache stores absolute times. See [annotation](../screenshots/2026-12-24-event-annotation.png)
and [trigger](../screenshots/2026-12-24-event-trigger.png) before save.
The test restored both journals in reverse order, leaving no loose files
in disposable Data. Installed Data stayed archive-only.

The save is journaled with per-file replacement and rollback, not a single
filesystem transaction. Ten write-back tests include a failed second write,
external changes, physical loose overrides, drift repair, byte preservation,
second FootBack in TurnLoopingRight, rejection of tied FootBack entries in
StaggerBackLarge, and first FootFront 0.2 → 0.15 in precisely six WalkForward
variants sharing one annotation. Three SpeedData and five stance unit tests
passed. No new gait or fitting runs.

Offline source inventory: the first pass opened 39/46 creature projects.
Seven had multiple HKX files with the project's basename (including
AtronachFlame); `Single` on path suffix failed. Requiring `hkbProjectData`
fixed all seven. Replay `d802b322a522cb82d9c4eab2d03b6dbfb8b2ba6256669f4eb6bc3017071a7fe6`
was tested offline with the write-back suite and `AnimationWriter.events.label`
on every event of the 46 creature projects in `projects.json`. Of 16,450
cached occurrences, 10,811 resolved with matching times and 35 with drift.
Blocked: 3,738 shared across projects, 904 missing or ambiguous generators,
869 missing or ambiguous peer occurrences, 51 tied cache occurrences and
42 unresolved HKX occurrences. HorseProject: 234 resolved, 159 unavailable
generators and two tied entries. These are resolution counts, not dispatch
tests. In particular neither Draugr project has an eligible source edit.
No inference from movement index to HKX slot, no virtual load-order resolver.

Before enabling
cross-project writes, enumerate and present the affected projects and verify
their character bindings and cache entries together.

### AnimationData agent and world travel

2026-12-24, Skyrim SE 1.7.104.0 unpacked, SKSE 2.3.1 Debug, trial 2436.
Replay `d802b322a522cb82d9c4eab2d03b6dbfb8b2ba6256669f4eb6bc3017071a7fe6`.
The first HLED trial `aed05615301b4bb5b3e8d77a6d4844d6` (DLL
`783fcdc665ec7e8bcbdb8ecb838a38b6a875cc09f0ec38211838090d3df1039d`)
captured 57 consecutive reads of each BearProject attack but failed the
continuity test. The end hold went from 0.783833 to 0.783667 as dt varied;
the sampled start stayed at 0.766667. The chart incorrectly showed just the
last step. Compare `time - dt * rate` for a wrap instead. The raw XYZ delta
also cannot distinguish the two attacks.

Ghidra `1405486e0.c` and unpacked PE instructions: 32703 samples the
previous rotation and transforms weighted translation (`0x140548b33`),
tests the byte at playing entry +0x18 (`0x140548bc5`, RBX points at time),
negates X for the mirrored clip, sums and divides by total weight
(`0x140548c12`), then scales XYZ after `0x140548c42`. Read the resulting
vector on return to 42246, before any subsequent adjustment. Each call
receives an actor-local sequence number. Project once per step using
observed yaw; compare with the next pre-step position, excluding the last
unpaired delta. Both paths use the first read's heading as forward. The
projection measures the animation agent's request, not the cause of the
remaining gap.

HLEE `0x45454c48` uses 88-byte records including agent output, contributor
count, mirror byte, yaw and step. Two setup failures in disposable Data:

- `d595536299d044c48da47bb7dad10b2b`, DLL `955d369bb3e1e76d0310dce31143bee7863d1028e6b636fb16c412324ce2d2cc`:
  the left bear entered LayDown at draw 26 and did not play its attack.
  The right bear played the mirror. Sending the graph event did not
  guarantee a transition.
- `6533e6a2bf114702804cc98c176ef45e`, DLL `8c6aff1bae8bd9f211fb80a6d79841556fb11c070b65cba260022f7f2961fc53`:
  separated spawns and sent both attacks at draw 12. Both preview paths
  passed, but the second cold bear was already entering LayDown at draw
  12 and stayed in LayLoop despite repeated requests.

Final DLL `8ba3d09eb30a1cd87c9a74a05e37cb83d829bd7264bdf006de6d174a96ac85c9`,
119 AE IDs, 26 RTTI tables, 16 dispatch slots. `--travel-smoke` places two
EncBear in QASmoke 500 units apart, sends `attackStart_AttackLeft1` and
`attackStart_AttackRight1` on draw 5, with a bounded `idleLayExit` and
retry only for missed clips. WineDbg checked 38048 with the left tag and
`animation::replay` at `plugin.cpp:388`. Both attacks started at draw 7 in
both fresh processes. [Inspector frame](../screenshots/2026-12-24-travel-bear.png)
and `build/havok-live/travel-{preview,cold}.{log,json,jsonl}`, `travel-report.json`,
`animation-history/330516ef47d245998ceaa4805f9d919b`.

```bash
python3 HavokLiveEditor/research/actors.py --travel-smoke --screenshot
python3 HavokLiveEditor/research/actors.py --travel-smoke --offline
```

| AttackLeft1 variant | Preview multiplier | Saved multiplier | Paired steps | Agent XY | Actor XY | Endpoint gap |
|---|---:|---:|---:|---:|---:|---:|
| Left | .75 | 1 | 48 | 74.73 | 73.01 | 1.72 |
| Mirrored | 1 | 1 | 48 | 99.63 | 95.63 | 4.22 |
| Left, cold | 1 | .75 | 51 | 74.72 | 73.42 | 1.31 |
| Mirrored, cold | 1 | .75 | 52 | 74.72 | 74.33 | 0.43 |

Only the five XYZ lines of shared key 4 changed in 170,724 lines. The
offline check independently interpolates archive translation and rotation
at half-key times. Each bear attack was single-clip: use the inverse
previous Z rotation, then reflect X for the live mirror flag. Max per-step
error below 0.000014 units against both the sampled translation and the
returned XY without fitting a scale. A corrupted step, mirror flag or
translation failed replay. The gap is a vector distance, not a difference
of distances. All experimental bear saves were rolled back.

On the same HLEE build, `actors.py --animation-smoke --screenshot`
(`297358739cf541e8a2d9c32373ab5bfc`) passed preview, undo, cold and
cache-only event checks. The [horse frame](../screenshots/2026-12-24-travel-horse.png)
shows 89 paired steps: 75.48 u predicted vs 27.62 u observed, gap 47.86 u.
World movement levelled off before the requested forward peak. In 40
blended Attack2 steps across three processes, all contributors reported
the same agent output and pre-step position. Each chart integrates that
output only once. The cache-only HitFrame at 0.9 still arrived at 0.578 s.
Sandbox and temporary INI cleared; installed Data remained archive-only.

Controller comparison, using the existing [horse runs](#moving-horse-verification)
without new calibration: TrotForward and TrotForwardSlow share key 79,
182.344 units over 0.6 s. Multiplying this cycle mean by the measured clock
gave 245.00 u/s in run 8 and 248.33 in run 9. World XY was 249.88 and
250.21 u/s. That clock-based estimate is not an observed 32703 return.

### AnimationSetData consumers

2026-12-24, Steam 1.7.104.0, SKSE 2.3.1 Debug. [Engine paths and selector
rules](animation-sets.md) · [WineDbg probe and offline replay](set_probe.py)
· [HKSK fixtures](Replay/SetProbe.cs). **The same horse used set 1 for
race attacks and set 2 for graph preload.** The clip still played even
when the race map had neither attack.

The five final captures used 239 verified IDs / 40 RTTI tables / 35
dispatch slots. After following the callbacks and combat context through
save/load, `verify.py --live` passed **273 IDs / 47 tables / 49 slots**.
Read-only Ghidra export: 118 functions, `build/havok-live/set-analysis/`.
The original stock capture stopped after the first graph variable lookup;
the final probe stops after each return and checks the success byte. The
first split run was blocked before launch by a duplicate TESRace ID
195941; removed the duplicate and verified both databases again.

SHA-256 for the five comparable runs:

```
30af638e6b0fa0d310985eb71e97e77bd5a0c3b22a6bf47baffcd59ed1a12ac7  SkyrimSE.exe.unpacked.exe
8ba3d09eb30a1cd87c9a74a05e37cb83d829bd7264bdf006de6d174a96ac85c9  HavokLiveEditor.dll (HLEE)
3e6bde66d69b1e8b3216476df0f989a422449172ee469187bcb336648f666a23  Replay.dll (Release)
bee339df3e540b943560c4c760e3bb2903b3a904fed6b855cd74ec5a933c6c8a  HKSK.dll
2598b5a040f5d8f3478aa15613e19f810b61c977f2ef991748d11b75440b765d  stock
1d6f565617c4b93fd0b73655f8c74c3cf48a57336b27394fda7c8713bf88c0e8  omit
daf7ac4957080b89b5cb8d63d906fc3131e3156a8b99cee6860391f6c5db9f47  split
3cd4f70787dde6dfcef41dd102646e19d3fc7849e49619a62634b09f225f907d  hands
9be63b362ef05d293dd47a2edaf3746ebe23987fb2ff7949a44b8e4a2f1a86f7  paired
```

```bash
dotnet build HavokLiveEditor/research/Replay/Replay.csproj -c Release
for mode in stock omit split hands paired; do
  python3 HavokLiveEditor/research/set_probe.py "$mode" || break
done
python3 HavokLiveEditor/research/set_probe.py paired --offline
```

One disposable QASmoke process per mode, two horses, trial 2436.
`Replay --set-index` checks an exact 801,906-byte round trip of the
archived cache, keeping disk names and compacted indices. `--set-fixture`
emits the corresponding bytes; only modified runs create a loose file
in sandbox Data. Logs and JSON: `build/havok-live/set-<mode>.{log,json}`.
The offline selector matched 40 queued results and 100 graph indices
including misses. All five sandboxes and temporary INIs cleared; no
installed loose caches or HKX.

| Change to HorseProject | Queued base → after Draw | Graph Draw index → file | Race 0/0 index → attacks | 63989 for Attack2 | HitFrame local s, both |
|---|---|---|---|---|---:|
| stock `FullCharacter.txt` | 51 → 51 | miss → chicken | 0 → 2 | no | .5773 |
| omit Attack2 ID only | 50 → 50 | miss → chicken | 0 → 2 | yes | .5723 |
| split: move ID into `Stance.txt` | 50 → 51 | 1 → Attack2 | absent → 0 | no | .5802 |
| hands: move attacks there too, require both hands = 0 | 50 → 51 | miss → empty | 1 → 2 | yes | .5742 |
| paired: also add ungated `Preload.txt` with same key and ID | 50 → 51 | 2 → Attack2 | 1 → 2 | no | .5810 |

Draw resolved to `combatStanceStart`. In `hands` and `paired`, 43625
supplied 0/0, but the live graph failed the first `iLeftHandType` read.
An unreadable variable is not zero. In `paired`, 32633 continued to the
next matching swap key. The race index was measured from the unarmed
array pointer relative to the live project set base, not inferred from
the event. Where present, both entries were `attackStart_Attack1` and
`attackStart_Attack2`, moving flags clear. `hands` shows that queuing
the ID earlier does not guarantee a hit at activation.

Single-set graph misses on Draw and idle requests supplied the one
global ID, chicken `AggroWarning1.hkx` `[329189360,7891816,2725300844]`,
also the first triple in the archive. Count 402580 = 1, distinct from
the permanent limit 385995 = 5. This did not replace the horse binding.
The loader was null at cache publication, then 401579 and 407512
pointed to the same instance with vtable 232940 at clip activation.

Control: queued `WeapEquip` missed for DefaultMale and FirstPerson
with hands 0/3. Their graphs also provided mounted = 0 (`iWant…` and
`bWant…` respectively), selecting `1HMSolo.txt` at 6/362 and 3/57
(178 + 209 files). Base indices 0 and 39 produced 106 + 62 files;
FirstPerson runtime 39 is disk 75.

Observed WineDbg stops, `SKSE64_Initialize` (`skse64.cpp:173`) then
`skyrimse.exe.unpacked` at base `0x140000000`:

- 32629 (WolfProject 0/0) returned to RVA `3e8f8a` in 25387, then
  `3e616e` in 25303. 43625+239 (`7da849`) saw the queued result under
  13106. Graph return `544c0d` and variable read return `5441dd` traced
  to 38047 (`6b6141` base, `6b6169` Draw).
- 63968 at `be7410` under `7da245` → `7034f7` (43621 ← 39625) took
  one fallback ID or an empty list for the unmatched horse idle.
- 63981 at `be8630` saw binding 1 and `[922044538,7891816,2682081315]`.
  In `omit` and `hands`, 63989 at `be8f30` took that ID, returning to
  `be871a` → `ae7b96` (63981 ← 59252). This proves demand, not disk I/O.

### AI melee prediction

Trial 2436/7, HLEE, same unpacked PE, SKSE and HKSK as above.
[Combat probe](combat_probe.py) · [Prediction path](animation-sets.md#attack-prediction-not-event-dispatch).
The SKSE main-thread task calls `Actor::StartCombat` (38561); it never
sends a graph event. The inspector watches Attack2. Stopping at 49176
only proves that a context is being built, not that an attack is chosen.

Initial controls (`build/havok-live/combat-*`, Replay `3e6bde66…`, DLL
`3847abe15ecef62b602ad1a5687ad395a469f28984a017c231eabfbbe4546069`):
EncHorseGrey stock and cache-only, Shadowmere stock and EncWolf stock
all built candidates but never reached 49171. In the first two, the
Attack2 times were .566667 and .9, reach 126.81317 and 113.58247.
With Confidence 4 and Aggression 3 on the spawned horse, the start
stop still showed a gap of ~1,398 units to the player (`melee-far`,
`ecd155c19c8810006401a3c78a9e85d065236bd08e0d910dad95dd50978110b6`).
Requesting (-363,1845) also placed the horse at (-1728,1731), player
(-363,2035) at start (`melee-reposition`,
`f6782cc7cf21e3e6e4c4736300e32526bd634ec3ec100cc3e07df1f49171e53c`).
Use a second spawned actor on the tested QASmoke path instead.

Final pair: EncHorseGrey (068D6D) vs EncDeer (0CF89D), 219.57 units at
start. On the spawned attacker only, set and read back Confidence and
Aggression via Character +B8, 207896 slots 4/1 (38465/38462). 277 AE IDs,
48 RTTI tables, 51 slots; startup checks passed live. SHA-256:

```
95e773fbaf731664dbf6ff2e2cd60aef695ce623a47f4ae700af2f5e211b6943  HavokLiveEditor.dll
8979a5dfb37ba487aadb4db2e3af8a9a39260a0d078322feec3e0b1eb6fe5373  Replay.dll
eb0db395ee48e894e5d3de2e3ebcb62294b3f3786a0265269251e3358dc765cb  stock AnimationData
9512eb29b434e09051984292ee2988a02529b81a9788144d98c787ef4c1778ef  cache-only AnimationData
41d844d4a8b5f02213f8443a2c48e516c763f2c2bccdf5190ad25c93a8c106f0  moving SetData
```

WineDbg: `SKSE64_Initialize` (`skse64.cpp:173`), then
`skyrimse.exe.unpacked` at base `0x140000000`. StartCombat success at
RVA `6c982b` from `plugin.cpp:613` (task queued at draw 70). At draw 74,
27400 at `449f20` returned to `8b9415` → `8b9178` → `8ba6c7`
(49177 ← 49176 ← 49198). Check and send results in AL at `8b8169`
and `8b819a` under `8b969d` (49170 ← 49178). These are separate from
actor event receipt. In stock, the first Attack2 passed both tests at
draw 94, sample count 372; the actor received HitFrame on sample 502.

| Mode | Builds | 49171 checks (all / Attack2) | Successful sends (all / Attack2) | Attack2 +24 s | Attack2 +20 | Attack2 receipt, local s |
|---|---:|---:|---:|---:|---:|---|
| stock | 1 | 6 / 3 | 5 / 3 | .566667 | 126.81317 | .5785, .5795, .5797 |
| cache | 2 | 18 / 9 | 2 / 1 | .9 | 113.58247 | .5725 |
| refresh | 2 | 17 / 8 | 2 / 0 | .566667 → .9 | 126.81317 → 113.58247 | none |
| moving | 1 | 11 / 5 | 2 / 1 | .566667 | -1 | .5725 |

Time factor +34 = 1. Attack1 remained at .866667 s / 1.11268. In
`cache`, 49171 accepted Attack2 at draw 433 and the send succeeded at
sample count 1728. At receipt (1850), binding 1 still showed clone
event 25 and the HKX annotation at .566667. The first offline checker
assumed a single context and rejected this capture. A second 49176 at
draw 737 started with key -1 and null array. Now check both candidates
per build, plus both on explicit resampling. Replay passed all four
captures against the stock half-time motion curves. Attack choices vary;
counts are observations, not estimates of attack probability.

`moving` changes exactly byte 776077 of the loose SetData (ASCII 0 → 1).
The other five SetData fixtures still match their recorded hashes.
Attack2 kept hit Y = 126.81317 and end Y = 101.823, but +20 became -1.
All five Attack2 checks and zero Attack1 checks stopped at `8b84fa`
after the attacker speed call 37957, before multiplication by time.

**Refresh control.** In `refresh`, stop at `53ff45` under `449f9d` to
identify the Attack2 HitFrame float (32577, R9+8). After the initial
build, change that float to .9 in the disposable process. At `8b92ae`
compare the real hand key (always 0) against the following controlled
states of the same context. Read back the candidate and context maximum
at `8b7ebb` immediately after 49177. The actual race map is unchanged.

| Draw | Cached key / pointer before compare | Array lookup | Attack2 time | Reach = context max |
|---:|---|---|---:|---:|
| 94 | 0 / original | skipped | .566667 | 126.81317 |
| 221 | -1 / original | same pointer | .566667 | 126.81317 |
| 476 | 0 / null | skipped; pointer restored after read | .566667 | 126.81317 |
| 489 | -1 / null | original pointer, both clips resampled | .900000 | 113.58247 |

49171 saw the old Attack2 prediction at draws 221 and 476, the new one
at 489. At draw 725 a second 49176 with a different context address
and the same actor and race array also read .9. Only Attack1 was sent
in this run. This demonstrates the nested tests, not a natural equipment
change or save/load. Never retain the context address for later UI use.

```bash
bash HavokLiveEditor/build.sh
for mode in stock cache refresh moving; do
  python3 HavokLiveEditor/research/combat_probe.py "$mode" || break
done
python3 HavokLiveEditor/research/combat_probe.py refresh --offline
```

Requires the stock `build/havok-live/projects.json` for offline comparison.
Each live run uses a separate sandbox, captures `melee-HorseProject-<mode>.{log,json}`
under `build/havok-live/` and exits. `refresh` writes test inputs via
WineDbg only in that process. The comparison needs four decisions in
one context; stock and cache need at least one watched Attack2 receipt.
All sessions ended; no temporary INI, sandbox or installed loose HKX/cache.

### Creature set inspector

2026-12-24, [operator guide](../docs/animation-sets.md) ·
[seven checked call sites](animation-sets.md#inspector-observations) ·
[stage and replay](set_inspector.py). HLEE session layout, optional `SET2`
project file and TSV observations copied into the JSON capture. The DLL
only installs these seven probes when the file is present. Same unpacked PE,
SKSE and HKSK as above; 277 AE IDs, 48 RTTI tables, 51 slots. Final SHA-256:

```
2d99f7503b1ba7abe4fbf260549265974ba5c04f5e6a14723101ef3d46b7f2ef  HavokLiveEditor.dll
7951920c8d7804c4827e531f11520b4b307197520c96a406fb40e325e58a18a4  Replay.dll
```

```bash
bash HavokLiveEditor/build.sh
for mode in stock omit split hands paired moving; do
  python3 HavokLiveEditor/research/actors.py --set-smoke "$mode" --screenshot || break
done
python3 HavokLiveEditor/research/actors.py --set-smoke paired --offline
python3 HavokLiveEditor/research/actors.py --project SphereCenturion --inspect-sets --combat --screenshot
python3 HavokLiveEditor/research/actors.py --project SphereCenturion --inspect-sets --offline
python3 HavokLiveEditor/research/combat_probe.py refresh --inspector
python3 HavokLiveEditor/research/combat_probe.py refresh --inspector --offline
```

`build/havok-live/inspector-<mode>.{json,log,png}`. WineDbg stopped at
`SKSE64_Initialize` in `skse64_1_7_104` (`skse64.cpp:173`), then the
constructors and manager publication, first speed query `skyrimse.exe.unpacked`
RVA `bdd870` and final camera switch `8f8de0` via `ForceFirstPerson`
← `motion.cpp:324`. Selector replay matched **80** horse requests, including
misses. Loaded indices below; queue and graph columns refer to
`combatStanceStart`. A dash is a miss before graph fallback.

| Fixture | Race owner | Queue | Graph | Type-0 AI observations | Attack2 binding frames | HitFrame receipt (local s) |
|---|---:|---:|---:|---:|---:|---|
| stock | 0 | – | – | 6 | 272 | .5697, .5727, .5700 |
| omit | 0 | – | – | 0 | 180 | .5738 both |
| split | – | 1 | 1 | 0 | 180 | .5772 both |
| hands | 1 | 1 | – | 0 | 180 | .5768 both |
| paired | 1 | 1 | 2 | 0 | 178 | .5778 both |
| moving | 0 | – | – | 9 | 180 | .5762, .5768 |

`stock` and `moving` used the deer target; the others replayed on two
horses. Binding 1 matched the Attack2 ID on every watched frame, even
when omitted from all sets. The fallback table held the chicken ID.
In `hands` and `paired` a failed graph read of `iLeftHandType` differed
from supplied 0. `paired` selected `Preload.txt` on the graph while
`Stance.txt` owned both attacks. Attack2 hit length was 126.81317 in
both combat trials. Its reach changed from 126.81317 to -1, leaving
Attack1's 1.11268 as the moving trial's context maximum.

**File round trip.** The five modified fixtures used `CacheWriter.commit`
on temporary `Data/meshes/animationsetdatasinglefile.txt`, reopened the
result with a new reader, checked exact fixture bytes, loaded in a fresh
process, then rolled back to archive-only. Hashes match the six fixtures
above. Existing loose, mixed-case path control: 801,906 → 801,953 bytes
for `split`. Rollback refused a subsequent external change and restored
the exact original once the expected revision was back. Only the test
driver writes these fixtures; the inspector has no save command.

**Coverage.** Offline staging of the two manifests succeeded on all 46
stock creature projects (4,334 clips, 377 attacks, 133 disk sets, 132
predicted loaded; `set-inspector-inventory.json`). This is not a live
survey. Only `Sphere_Crossbow.txt` (disk 3) had no usable ID.
In the first live sphere trial (`actors-SphereCenturion-sets-12fe1f9d`,
DLL `12fe1f9d0732ce5af671b8faa3107cce761bfed8f7d84ebb1a6aa368831e5a64`,
Replay `7426790f099d05380db6ea0d70a85e2cf6c920865060a4d83ed07ff93d940aa2`),
all 400 selector requests replayed. Queued `WeapEquip` supplied 7/7,
graph left = 7; both missed. Hands at draw 6: 7/7, no array. Draw 36:
0/0, `Sphere_1HMCombat.txt` (L1). Draws 37/85: six type-0 candidates
from seven mappings (`bashStart` excluded). All six reaches reproduced
within .00001 using `projects.json`, max 188.75842. No binding observed
for the watched BackSlash clip in this capture.

The final sphere build repeated the same hand transition and candidate
values. All 390 selector requests replayed. A positional comparison of
the two captures failed: the first candidate changed from Chop to Stab.
Joining by draw and event matched all 12 results. The per-mapping lookup
flags showed six samples at draw 37 and six reuses at 85.

**Independent refresh check.** The first instrumented build (`376fda77…`,
Replay `db5ef5f1…`) matched 20 observations before adding the binding
IDs. The final `melee-HorseProject-refresh-ui` capture matched WineDbg
on all six observations. StartCombat came from `plugin.cpp:622`; the
key comparison at RVA `8b92ae` had `sets.cpp:213` on the stack. Compare
the controlled returns at `8b7ebb` against the native candidate rows:

| Draw | Observed source s | AI time s | AI travel reach | Attack2 sample |
|---:|---:|---:|---:|---|
| 74 | .566667 | .566667 | 126.81317 | build |
| 126, 202 | .9 | .566667 | 126.81317 | none, refresh pending |
| 314 | unresolved (null array control) | .566667 | 126.81317 | none |
| 421 | .9 | .9 | 113.58247 | resampled |
| 572 | .9 | .9 | 113.58247 | reused |

The debugger independently read .9 from the source at draw 314. The
inspector did not follow a saved address when the mapping was missing.
Attack2 receipts: .5827, .5677, .5737 s. All sessions ended; no sandbox,
temporary INI, installed loose cache or HKX remained. Both local model
PIDs were unchanged.

### MovingAttack editor

[Launch and rollback](../docs/animation-sets.md#preview-and-save-movingattack) ·
[Call lifetime](animation-sets.md#movingattack-preview-lifetime) ·
[Live verifier](set_trial.py) · [Single-digit patch](Replay/SetPatch.cs).
HLEF extends the session with a distinct 1,224-byte SetData mailbox
at offset 34,818,536. Only `--edit-sets` and the temporary edit trial
arm this writer. The optional `SET2` manifest is unchanged. The eighth
checked call, `49177+bf` → `38580`, matches PE RVAs `8b92bf` → `6ca2f0`.

```bash
bash HavokLiveEditor/build.sh
python3 HavokLiveEditor/research/test_set_write.py
python3 HavokLiveEditor/research/actors.py --set-edit-smoke --screenshot
python3 HavokLiveEditor/research/actors.py --set-edit-smoke --offline
```

Same pinned unpacked PE, SKSE 2.3.1 Debug, HKSK and 277/48/51 checks.
First single-pair proof: `build/havok-live/set-{edit,cold}-be6853a4.*`,
DLL `be6853a4afa6eda130abb2e838f765e2ce288234561dea6dc476d365a4a9e64a`.
Attack2 built at draw 74 with reach 126.81317. The same context resampled
at 130 (preview, -1), 250 (undo, 126.81317), 463 (redo, -1). A new build
at draw 862 took the preview without forced invalidation. The first
process took the attacker-speed branch five times, the fresh loose-file
process three times. This is explicit invalidation at AI evaluation,
not automatic detection of in-place edits.

The archive-only edit changed exactly byte 776077 of 801,906, from
ASCII 0 to 1. The new bytes matched the `moving` fixture. The second
process opened this revision with preview and writer off. Rollback
removed the first loose file. Offline writer checks covered a reverse
edit over an existing loose revision, wrong hands, labels, ranges,
stale files, an unowned split and the paired override. SphereCenturion
has `attackStartBackSlash` in two sets: 0/0 rejected disk 0 and changed
only the matching entry in disk 1. Ten AnimationData writer tests also
passed after sharing the single-save worker.

**Two-pair control.** The edit trial now spawns a second horse/deer
pair and starts their combat at draw 150. The horses share the race
array. The control must retain the original maximum and Attack2 reach
while the selected actor uses the overlay. The verifier also checks
Attack1, the private array during sampling, the canonical pointer on
subsequent checks and the absence of speed-path hits on the control.
Attack choice and subsequent targets are up to the AI.

The first attempt (DLL `257da39a18e6e1864ea44ea7f13922b39f2adc1d0212aebad47edab4e0c4ee0d`,
`set-edit-257da39a.json`) failed the binding join. The last watched
frame, sequence 5682 on FF00081B, had no TSV record. All 495 earlier
bindings matched. A graph worker could publish `Live.ready` after
the render thread stopped collecting bindings. `sets::publishFrame`
now publishes the ID and ready flag under the same lock used to close
the snapshot. Frames finishing after closure are not published.

**Final replay, 2026-12-24.** `build/havok-live/set-{edit,cold}.{json,log}`
and [confirmed preview](../screenshots/2026-12-24-sets-confirmed.png).
SHA-256:

```
30af638e6b0fa0d310985eb71e97e77bd5a0c3b22a6bf47baffcd59ed1a12ac7  SkyrimSE.exe.unpacked.exe
b46a980985c90fbce7401e5838786249eb55f9eada2fe233a0d91cf91303019c  HavokLiveEditor.dll
c1607d29facd504b1eb96940adc7e008357a556c9b18e4e4a901db2341b52ca1  Replay.dll
bee339df3e540b943560c4c760e3bb2903b3a904fed6b855cd74ec5a933c6c8a  HKSK.dll
41d844d4a8b5f02213f8443a2c48e516c763f2c2bccdf5190ad25c93a8c106f0  saved and cold-loaded SetData
```

WineDbg stopped at `SKSE64_Initialize` (`skse64.cpp:173`), then in
`skyrimse.exe.unpacked` with the combat task at `plugin.cpp:628`.
Returns at RVAs `8b92ae` and `8b92c4` had `sets.cpp:274` on the stack.
The key/array checks, attack samples and stores agreed with the native
observations. `-1` below is the speed-mode sentinel, not a distance.

| Actor | Draw | Action | Attack2 reach field | Context maximum |
|---|---:|---|---:|---:|
| FF000803 | 74 | Original build | 126.81317 | 126.81317 |
| FF000803 | 98 | Preview | -1 | 1.11268 |
| FF000817 | 151 | Control build on shared array | 126.81317 | 126.81317 |
| FF000803 | 170 | Undo | 126.81317 | 126.81317 |
| FF000803 | 234 | Redo, shared save requested | -1 | 1.11268 |
| FF000802 | 74, 897 | New process, writer off | -1 | 1.11268 |

All three transitions forced resampling in the same context. Attack1
remained at .866667 s / 1.11268, Attack2 at .566667 s. Five speed-path
stops on the edited horse, none on the control (ten stock predictions),
four after restart. Watched Attack2 bindings matched 480/480 and 161/161;
both horses received HitFrame, as did the cold horse (.5710 and .5827 s).
All 15 selector requests replayed. The saved and reopened hashes matched,
rollback restored archive-only Data and the independent offline verification
passed. Both sessions ended; no temporary INI, sandbox, installed loose
cache or HKX remained. Both local model PIDs were unchanged.

### Horse Idle HKX reload

2026-12-24 · [Operator guide](../docs/idle-reload.md) ·
[Dispatch and lifetime](animation-sets.md#idle-resource-lifetime) ·
[Cache trace](idle_probe.py) · [Watcher and verifier](idle_reload.py).
Stock SE 1.7.104.0, SKSE 2.3.1 Debug, two EncHorseGrey in third-person
QASmoke. One display-backed process at a time; files under `build/havok-live/`.

```bash
source ./native-env.sh
bash HavokLiveEditor/build.sh
python3 HavokLiveEditor/research/test_idle_reload.py
python3 HavokLiveEditor/research/idle_probe.py
python3 HavokLiveEditor/research/idle_probe.py --cold
python3 HavokLiveEditor/research/idle_reload.py --smoke --screenshot
python3 HavokLiveEditor/research/idle_probe.py --offline
python3 HavokLiveEditor/research/idle_probe.py --cold --offline
python3 HavokLiveEditor/research/idle_reload.py --offline
```

SHA-256 (individual native builds below):

```
30af638e6b0fa0d310985eb71e97e77bd5a0c3b22a6bf47baffcd59ed1a12ac7  SkyrimSE.exe.unpacked.exe
334646f72d34fc7c7eec3f4ccce4dbee90937b0ae568d949b230a4316c9a5fc2  Replay.dll
bee339df3e540b943560c4c760e3bb2903b3a904fed6b855cd74ec5a933c6c8a  HKSK.dll
c6027e2b19625effc2efb9b22a4bf744d193b79b2e855a8ef9c17902852d3482  stock Idle (6,560 bytes)
5628cfea5f8e1e637c83e4e80ecd5e1ed49518de5b79070a552e02ce47f135f9  interleaved template (311,584 bytes)
31380836a4ee36758ca453c08734580fe5db06f8599b416a53118956797bc841  Horse_COM Z +12
ea686e79503af055d6c6049aedf72235ffe22ca7e89c5043d669f5149d07aa00  Horse_COM Z -8
73d9b3aa7dca851d3319c7e430d7efe51909a8373ddfd268272aa121c6e95b7f  truncated template (1,024 bytes)
```

**Cache control** (`idle-cache.{json,log}`, HLEF DLL
`b46a980985c90fbce7401e5838786249eb55f9eada2fe233a0d91cf91303019c`,
283 IDs / 51 RTTI tables / 53 slots). Trial 2, no reload hook. WineDbg
stopped at `skyrimse.exe.unpacked+be8630` from `ae7b96` and `aeacd4`
from `ae8b7d`. Replaced the loose stock bytes at draw 18 with +12.
FF00080C: 9 activations, 310 samples. FF00080F: 16 activations, 421
samples. Across 22 distinct control addresses and two graphs, one
entry, binding and spline object, even after reactivation. No Idle
demand at 63989. The original assertion expected all 53 tracks;
every R8D was **39**. Corrected the partial-count check and replayed
the recorded trace. Do not edit the shared resource for one actor.

**Cold control** (`idle-cold.{json,log}`, 284/51/53, DLL
`0ee3239969e09006d28fdea0379468c0f1f2306defbf7cb52fbf00e939fe6e18`).
Same +12 file in place before startup, trial 2 again. At `aeacd8`
after slot 4, both controls now led to one **interleaved** animation.
All six samples per actor had 39 tracks. Output Z ranged 124.431–124.512
on FF00080A and 124.431–124.466 on FF000819. Removing the temporary
loose file restored archive-only lookup and the original archive hash.

**Live preview.** Trial 8, key 2436. `--idle-template` decompresses
once with Mopper, writes through HKSK and follows the packfile's local
fixup for the transform array (offset 2944). The watcher requires two
equal reads at least 12 ms apart and exact non-pose bytes. Tests cover
truncation, extra bytes, header and tail changes, root, NaN, padding,
quaternion norm and scale. The HLEH mailbox at 34,819,760 carries a
307,824-byte pose, a single outstanding serial and 8,192 sample slots.
The plugin checks the pose again, publishes during `drawn()` and keeps
the last accepted revision on rejection. No engine owner receives a
replacement pointer. Original bytes select the spline again.

**Earlier trials** (`idle-reload-smoke-<suffix>.*`):

- `first` (HLEG `fdc03947c7b1bb473f1a8edaa4cd68bc2b53287b1c03b462344141b350557421`):
  generation changed in 27.797 ms, but FF000806 left Idle between draws
  52 and 296. Scene convergence took **4,377 ms**. The fixed-window
  assertion failed and the timer reused the previous acknowledgement.
  Discard later timings. Match the exact pending serial and wait for
  both horses to be on Idle before each test write.
- `5380200a` (HLEH `5380200a5501b3708018b1a8213c328c762831bb94febc0c00c41160e74901e0`):
  added a ready-row boundary acknowledged after successful DXGI Present.
  Five observations 49.979–111.698 ms. The generic screenshot fired while
  both horses were out of Idle, before the first write.
- `0ee32399` (same DLL as cold): gated capture on the effective revision.
  FF000805/FF00080D passed all phases. Replaying 276 edited samples at
  their local times gave maximum Z error .00000914. Scene + Present
  58.552–64.870 ms. Despite 19790, both actors ended near X −1730,
  out of view of the player at X −363. Character slot A9 (37309) calls
  19790 and additionally updates the controller when R8B is set.

**Final replay** (`idle-reload-smoke.{json,log,png}`, HLEH DLL
`95648e63dd902027403b2d0ccd7328106e6b5862266f810f701ab3b071d7fde3`,
285 AE IDs, 51 RTTI tables, 54 slots). WineDbg hit `SKSE64_Initialize`
in `skse64_1_7_104` (`skse64.cpp:173`), manager startup and the final
`skyrimse.exe.unpacked+8f8de0` via `ForceFirstPerson` ← `motion.cpp:323`.
Only the two spawned references are eligible for the draw-12 positioning
task. They ended at (−717,2079) and (−662,1891). Compare the right-hand
horse at [draw 91](../screenshots/2026-12-24-idle-baseline.png) and
[draw 108](../screenshots/2026-12-24-idle-preview.png): scene Z
112.50 → 124.61, control 112.51 → 112.62.

Milliseconds from completed atomic rename to first observed matching
sample, matching scene node (within one unit) and successful Present
covering that observation. These include the debounce and observer
polling. Present is a display proxy, not a physical scan-out timestamp.
Draw is publication to the mailbox, not an assertion of consumption.

| Revision | Draw | Action | Generated ms | Scene ms | Present ms |
|---:|---:|---|---:|---:|---:|
| 1 | 33 | +12 | 28.082 | 46.682 | 61.134 |
| 2 | 51 | Truncated, retained 1 | – | – | – |
| 3 | 69 | −8 | 33.970 | 50.522 | 64.965 |
| 4 | 88 | Restore stock | 25.501 | 42.209 | 56.832 |
| 5 | 105 | +12 again | 30.226 | 46.836 | 61.339 |
| 6 | 123 | Restore stock | 25.143 | 41.739 | 58.298 |

From draw 5, FF000803 had 165 Idle samples, FF000807 had 190. All
seven phases passed. No missing Idle draws between samples. The control
never used the override and its scene Z stayed in 112.42–112.89. All
97 overridden Z samples matched interpolation of the exported 30 Hz
track at the individual live clip times (maximum error .00000914).
Both restores matched stock bytes. The cold process above used exactly
revision 1/5 bytes without the trial-8 hooks. Offline replay passed.
All sessions ended; the sandbox and temporary INI were removed, installed
Data had no loose HKX or merged cache, and both model PIDs were unchanged.

### Creature HKX reload

2026-12-24, Steam 1.7.104.0. [Operator commands](../docs/idle-reload.md)
and [binding/clock paths](animation-sets.md#creature-binding-and-clock-overrides-hlei).
HLEI, trial 8, 290 AE IDs, 52 RTTI tables, 58 slots. PE
`30af638e6b0fa0d310985eb71e97e77bd5a0c3b22a6bf47baffcd59ed1a12ac7`,
Debug DLL `d1392d54bb225c64a6f2ffaef62acc25cbd37e4d68ae90cce74de255451d5d93`,
Replay `c531f37aa13333d808ea48e5f10c3738037ca7063cdac94fff3e758344b6e69f`,
HKSK `bee339df3e540b943560c4c760e3bb2903b3a904fed6b855cd74ec5a933c6c8a`.
The shared mailbox still starts at 34,819,760. It carries a 32 MiB
bounded payload, 8,192 × 64-byte observations, 128 annotation changes
and a separate save/rollback handshake. The launcher stages the chosen
binding and maps in `hle-reload.bin`. Asset I/O runs outside the game.

**Inventory.** `Replay --reload-inventory` on the 46 stock creature
stems (JSON array on stdin) produced 2,628 project/path pairs, all
splines (`reload-inventory.jsonl`). 123 have float tracks, 108 explicit
maps, 13 of those default reference frames (DragonProject). The two
VampireBrute 180° loop turns have 80 implicit tracks for 66 bones:
`TurnL_180` rejected. Verified export/validation offline for
`DragonProject / CLIP_Hover_Exit_Default` (83 mapped tracks, 81 motion
samples) and `FalmerProject / AggroWarning_Clip` (85 transforms, one
float). Inventory counts do not measure live coverage. An offline
resolution check tried named cache/behavior intersections (Idle names
first) until one file resolved, decoded and validated per project.
44/46 had a single-project candidate (`reload-resolution.json`). All
408 candidates in each Draugr project were shared. After allowing
preview-only resolution for shared paths, `H2HIdle` passed for both
projects (binding 14, 84 tracks, same `_h2hidle.hkx`). Direct save
was rejected in both cases (`reload-resolution-shared.json`).
Reproduction: `python3 HavokLiveEditor/research/reload_trial.py`.
Final `reload-coverage.json`: 46/46 projects with a decoded candidate,
two preview-only. `Main_Idle_Wolf` and goat `IdleTrap` initially failed
the annotation order check; the resolver trial chose other candidates.
The wolf has consecutive groups of four breaths restarting at 0, the
goat has a bell at .667 followed by a bleat at .3. Both passed targeted
rechecks after allowing original, in-range timestamps in their authored
order. A retimed array must still be ordered.

**Failed probes.** Initial HLEI DLL
`c6977c9ec41f431cf0e33fd1b31a31cf8d8e8006c1aab19a7148bea049ec2a80`
with Replay `181ac68076bf69cc90186dda878c59cbe5d8df642e8dc8f5f515b9aa918d9cd8`:
EncDeer left Idle after the first edit (draws 49/51). Startup INI
`tdetect` with Replay `c531f37a…` also failed to hold them. See
`deer-reload-smoke.{first,tdetect}.json`. PE `ToggleDetection` entry
22854 at `3707a0` toggles byte +1 on 400315's pointee (`3707c5–3707d3`).
The deer fixture now clears and verifies that byte under WineDbg at
the first 63823 stop in disposable QASmoke only. The first six-change
run left just two scored draws after rejection (`-early.json`).
Check file length before invoking Replay and start the post-reject
dwell at acknowledgement. An early duration capture lost its report
to a stale Python import; recovered its loose file via the journal.
With DLL `d1392d54…`, horse Idle produced several clocks per draw
and gaps (e.g. control draw 36 → 233); `reload-duration.first.json`
failed the single-clock check. Use the continuous deer loop instead.

**Same-path replacement.** `idle-reload-smoke` and `deer-reload-smoke`
logs/JSON/PNG under `build/havok-live`. Stock deer `3d2ed557…`,
interleaved `f6cfe460…`, +12 `96a48e55…`, −8 `d064581d…`,
truncated `1d9a8529…`. The same seven phases passed on each pair.
Times below are completed atomic rename to matching scene + completed
Present in ms, with Idle active and an interleaved pose edit or stock
restore. No latency claim for arbitrary spline decoding or inactive clips.

| Target / control | +12 | −8 | Restore | +12 again | Restore | Edited samples / max Z error |
|---|---:|---:|---:|---:|---:|---:|
| Deer FF000800 / FF000813 | 64.011 | 65.112 | 62.296 | 67.451 | 64.686 | 74 / .00001534 |
| Horse FF000801 / FF00080A | 61.474 | 65.287 | 62.319 | 62.913 | 64.459 | 92 / .00000745 |

Revision 2 in each run was truncated; revision 1 remained active.
Both returns to the loaded asset matched its exact bytes. Both controls
kept the original sample path. Compare deer [draw 92](../screenshots/2026-12-24-deer-baseline.png)
and [draw 110](../screenshots/2026-12-24-deer-preview.png): target
scene Z 115.912 → 127.931, control 115.912 → 115.931.

**Independent Actors trials.** `actors.py --reload-smoke KIND --screenshot`
uses the same project loader, file watcher and save request as the panel.
The first process watches an external working HKX; only the selected
actor receives the revision. The worker rechecks the request hash,
winning sources and staged bytes, then saves into disposable Data.
Process two stages that exact loose winner and installs the observation
hooks with an empty mailbox. Both actors must use it without redirection.
Afterwards the journal removes the loose file. See `reload-KIND` and
`reload-KIND-cold` JSON/log pairs; unmodified AnimationData in each.

| Kind / saved SHA-256 prefix | Live target vs control | Cold pair |
|---|---|---|
| Deer pose `96a48e55` | Median Elk_COM scene Z 128.1069 vs 116.1069 | 128.1087 both |
| Deer duration `9e12f987` | 3 vs 1 wraps in 6.046 s, 1.666667 vs 3.333333 s | 3 each in 6.047 s, loaded 1.666667 s |
| Deer motion `c40bda83` | Median extracted Y per clip second 8 vs 0 | 8 both |

356 samples per deer from draw 25, 42 transforms. For motion, Replay
added a two-sample default reference frame to the same interleaved pose
track; divide the actual clone +B0 Y delta by the positive sampler time
step, excluding wraps. This measures Havok extraction, not world speed.
`reload-motion.log`: WineDbg `SKSE64_Initialize` in `skse64_1_7_104`
at `skse64.cpp:173`, first 63823 at `skyrimse.exe.unpacked+bdd870`,
then `+8f8de0` via `PlayerCamera::ForceFirstPerson` ← `motion.cpp:323`.

Horse `Attack2`, binding 1, original spline with just the HitFrame
annotation time word patched (.566667 → .9, `e2b28818…`). The earlier
`c6977c9e…` DLL produced actor receipts at .9165 vs .577 s, then .913 s
on both after restart. On `d1392d54…` the first pair received at .9015
vs .5785 s; during the subsequent startup amdgpu reported lost context
before the first 63823 stop (`reload-event-cold.interrupt.log`).
Kernel log 12:15:02: Skyrim graphics ring timeout and successful ring
reset. Rolled back the temporary file; no cold result from that process.
The first software-rendered live retry (`reload-event-software.json`)
had only nine samples per attack, below the 20-sample gate. The observed
receipt intervals (.5583 → .7197 and .8810 → 1.0423) bracketed the two
different thresholds, but were too coarse for the 60 ms check.

**Final event pair passed** (`reload-event` and `reload-event-cold`,
DLL `d1392d54…`). Software retry with `LIBGL_ALWAYS_SOFTWARE=1`,
`VK_DRIVER_FILES=/usr/share/vulkan/icd.d/lvp_icd.json`, temporary
960×540 windowed prefs and `iFPSClamp=60` in the event test INI.
91 samples per actor. FF00080B received HitFrame at .916667 s,
FF00080D at .566667 s. Both underlying clone and loaded annotation
still read .566667 s outside the scoped update. After cold load,
FF000808 and FF000810 both received at .916667 s and both sources
read .9 s. Cache stayed .566667 throughout. This is a fixed simulation
step check of event dispatch, not a latency measurement.

**Validation regression:** `python3 -m unittest discover -s
HavokLiveEditor/research -p 'test_*reload.py'` passed eight cases.
These exercise the strict original horse template and general decoding,
foreign track count, invalid quaternion, annotation order, nonfinite
duration, incompatible reference clock, stale revision, post-save
conflict and recovery over an existing loose HKX. A worker test drives
the actual save and rollback commands around a truncated working file,
recovery to the same edited bytes, and exact stock restore.

All four live/cold pairs passed offline replay. No remaining Skyrim,
loader or WineDbg process, temporary prefs/INI, sandbox, trial loose
HKX, installed loose HKX or merged cache. Local iGPU model and ComfyUI
active at cleanup. Next: stage 6, trace the active clone → authored
template and state transition for Horse Attack2 entry and return on
the same two actors before adding any evaluation controls.

### Behavior graph trace

2026-12-24, Steam 1.7.104.0, same unpacked PE `30af638e…` and HKSK
`bee339df…` as the creature reload. HLEJ, animation trial 9. `verify.py`
checked 304 AE IDs, 57 RTTI tables and 62 slots. `CacheTargets.java`
and raw disassembly: `226812[6]` (59336) reads `[r8]` and enters
59385 → 59386 with the event ID. The selector passes machine +80
(current state) and context behavior +B8 (event map) to candidate
enumeration. `226812[5]` (59335) advances +F0 (state time).
`226226[3]` (59510) tests the expression at +18 via 60025. For the
transition effect, `226738[23]` (59952) tail jumps to 60076, which
normalizes elapsed +84 against remaining +80 plus elapsed, then
calls 58448 at RVA `b29d44` with curve +5B and phase. The result
goes directly from XMM0 to XMM2 for `aed200` at `b29d5a`.

`Replay --graph-index` exports graph-local event and variable tables,
state edges, expression text, references, bindings and `__data__`
offsets from the actual behavior bytes. The horse root's local event
129 targets 21, nested 1; `FastReset` reads `blendFast` (26).
Wildcard 18 targets 0; `DefaultBlendFromAnimationDriven` reads
`blendFromAnimDriven` (59). Both serialized effect durations are zero.
`59381`, `59382` and `59303` (candidate collection, application and
output blend) added after the initial horse run; 307 IDs, same slots.

**First captures** (software Vulkan, `iFPSClamp=60`, QASmoke,
Replay `d9155aa4f5b989c849bfc2d119768643f2ba9e75e935b7314c30c23468ce014d`).
`graph-horse-initial`, DLL `7b3911edc7c3e64d5f15284b0bb8bf7cfd1c713df3b2ad185ade519cc49a1a84`:
FF00081D and FF000828 shared Attack2 template 11009 but ran clones
14849 and 4177. Each yielded 219 frames. Event 129 changed the
RootBehavior clone 0 → 21 at draws 49/79; nested Attack1Behavior
was 1, binding 1. HitFrame was received at .566667 s, and template
and clone both scheduled `returnToDefault` 8 ms before the end.
It arrived at 1.33333 s, draws 129/159, changing 21 → 0. `moveStop`
then changed DefaultBehavior 1 → 0. Both returned to Idle. Entry
weights .07407, .25926, .5, .74074, .92593 match smoothstep over
`blendFast`=.1. Twelve return samples per actor match
`blendFromAnimDriven`=.2. +60/+68 in the effect match **template**
tokens, not clone tokens. The dynamic blends themselves have no
packfile delta; their addresses are reused during a session.

`graph-bear-initial`, DLL `31e3748c5b2ce89a07a3d4dfadeedc8ca84f3f8e41b4a2cae99951fe39728560`:
the child QuadrupedBehavior resolved; exact string-count matching
missed the linked BearBehavior root and its variable words. FF000800
took child event 63 → state 22, binding 3, with true ordinary and
false mirrored predicates. The second bear FF000809 had already
entered state 6 (`idleLayStart`, draw 18); its later event did not
change the state. Keep this negative sample. Next: test prefix
matching with exact per-word names and earlier requests on both.

**Cross-file pair passed** (`graph-bear-prefix`, DLL
`f134384daf7bf35daedbc97a77b95af40a686f460d5d26051f711b7f2a051d8b`).
Matching the root generator with sufficient linked table sizes and
checking individual symbol names recovered all 84 authored root words
and every non-effect active node. Both bears (FF000808, FF00080E)
stayed in BearRootBehavior state 2. Attack2 event 49 in
`bearbehavior.hkx` (`61fc46d5…`) was 63 through `QuadrupedBFR` in
`quadrupedbehavior.hkx` (`0debcac0…`). On both, `bMirroredAttack`
was true but `iCharacterSelector` was 0. The ordinary predicate
`(bMirroredAttack == 0) || (iCharacterSelector == 0)` returned true;
the mirrored AND predicate returned false. RootBehavior changed
0 → 22 at draws 9/12, 22 → 0 at 65/68. Binding 3, template 12937,
clones 1445 and 1385. `blendDefault`=.2 s in both directions;
11 and 12 measured weights. HitFrame .333333 s, return .933333 s.
WineDbg stopped at `skse64.cpp:173`, `+bdd870`, `+6b61a0` with
`attackStart_Attack2` from `plugin.cpp:433`, and `+8f8de0` on exit.
Next: test a bounded zero-time update at 58329 on one horse after
the entry blend, pass one normal tick and check recovery and peer.

**Clock probe** (`graph-step-first`, DLL
`525b1dbeb0f15ac0c0c907f5c1d7822d06e6746c0d26ec7c72d6a27c7b23722d`).
58329 still ran on every call. Substituted zero dt for FF000809 only,
draws 91–110 except draw 101. Attack2, Attack1Behavior and RootBehavior
stopped together. Local time .683333 → .700000 at 101, .716667 at
111. The return moved from draw 129 to 148 (+19); FF00080F ran all
80 normal attack updates, returning at 159. Neither missed or duplicated
HitFrame or return. This tests clock control in an already active
unblended attack; AI, world movement and asynchronous events are outside
that guarantee. Next: arm from the actual HitFrame, verify the trace
breakpoints and repeat both creature runs on the integrated build.

**Integrated debugger passed.** [Operator guide](../docs/graph-debugger.md).
HLEJ graph block at 68,912,180, session size 113,509,444. Up to 8,192
post-update frames, 128 active nodes and 256 root words per frame,
16,384 signals. Index by owning behavior, `nodeTemplate − data` and
exact node name, with the original packfile offsets and hash in the
capture. `seq` joins to animation/tag records. `order` is publication
order across frames and signals, not wall time. Tokens are local to
one process; use an adjacent frame to resolve a handler, never a global
clone-to-template dictionary. Graph controls are confined to trial 9.

Three QASmoke runs under software Vulkan and temporary 1280×720 prefs,
fixed 60 Hz simulation. Debug DLL
`c7405360f00938b047c0532851d92fe8fbcd90d4ab979e8f626a626e61f1f4a9`,
Replay `d9155aa4…`, PE `30af638e…`, HKSK `bee339df…`. 307 AE IDs,
57 RTTI tables, 62 slots. Zero drops and no unassigned active nodes
except the separately allocated blending effects. All three replayed
offline. Captures in `build/havok-live/graph-{horse,bear,step}.{json,log,png}`:

| Pair | Frames / signals | Evidence |
|---|---:|---|
| Horse FF000805 / FF00080E | 434 / 453 | T13061 → C4117 / C7097. Draw 50: `IsAttacking` and node `Attack2` stopped at step 47. `HitFrame` stopped at step 81, draw 84. Returns at 129/159. |
| Bear FF000802 / FF000806 | 438 / 261 | T8833 → C1385 / C1445. Same 49/63 remap and predicates as the prefix test. Enter 9/12, return 65/68. |
| Clock FF000807 / FF00080A | 438 / 409 | T12035 → C10773 / C9657. HitFrame handlers at 83, stop at 84, controlled updates 85–104. Local .583333 → .600000 on the single step at 95; .616667 on resume at 105. Return at 148 vs 159. |

`graph-step.log`: notification at `+6b61a0` from `plugin.cpp:434`,
exit via `motion.cpp:328`. All sessions ended. No sandbox, temporary
INI/prefs, installed loose HKX or merged files remained; iGPU model
and ComfyUI active. The panel steps the graph clock only. The original
update processes events even on a zero-time call. It releases on a
graph, binding, clip, timestep or transition mismatch and has a draw limit.

**Offline inventory.** The first folder scan failed at 44/46: extra
HKX files under goat and frostbite spider had a graph without data.
Replay `2529ae1d8f5515fe2ea2207795f9de3bdc64f41fa0b6590a1e0bd9d4a1a0eb4f`
skips empty graphs; the launcher checks that every behavior listed
by the event index is still present with its expected hash. The
horse and bear indices matched the live captures exactly. Running
`python3 HavokLiveEditor/research/graph_trace.py` produced
`graph-coverage.json`: 46/46 staged, 79 distinct files, 11,497 node
entries counting shared folders per project, maximum 155 variables.
Four negative replay tests rejected incorrect template offsets,
parent/child event confusion, inverted predicates and linearized
weights. Eight reload regression tests also passed.

### Graph lifetime and structural edits

2026-12-24, AE 1.7.104.0. Same unpacked PE `30af638e…` and HKSK
`bee339df…`. Initial `verify.py` checks: 321 IDs, 58 RTTI tables, 71 slots.
`CacheTargets.java`, the offsets CSV and disassembly:
Character's graph holder is at +38. `207892[2]` (38046) passes
holder+C0 (actor+F8, AIProcess) to 39840. Process+8 points to the
block holding manager +1A8 and cache +1B0. 39841 retains the old
manager while assigning the new one and links the cache at manager+70.
63373 uses the small array at manager+40 (inline at +48 for a
negative capacity word, otherwise indirect), count +50 and active
index +B0. Wrapper+208 is the graph, +210 the actor, +218 the model.
`207886[89h]` (37267) queues disable. 19801 calls 39841 with a
null input before freeing the process. At RVA `bc9d51`, wrapper
teardown calls `220287[7]` (58331) via the graph at +208.

**First probe** `graph-lifetime-first`, Debug DLL
`af16544b77af69d728e937cc17f06094978528962d7f416f0d97b05d34e96b96`,
Replay `2529ae1d…`, 898 frames / 747 signals. QASmoke FF000815 and
FF000819. 40255 at draw 181 left the first manager, wrapper, graph,
model and variables unchanged by draw 217. 37267 at 217, 19801,
37178, 19728 and manager detach at 218. GraphDeleting arrived on
the last old frame. At 219, WineDbg stopped in the manager and wrapper
deleting destructors 63411 → 63758, then 58331 → 58394 (graph);
all three deleting destructors had flag 1. Stack included `+bc041a`,
`+bd998e` and `+bc9d54` at deactivation, `+bc9fc9` and `+ad759b`
at graph destruction. At 19800 (237) process and manager were null.
63585, 39841 and 58328 installed and activated the new graph on the
same draw. Updates resumed at 239, G17 → G19, step 1. `graph+90`
was null; the active node list showed root T7523, C1165 → C4217,
peer G18 C4669. The shared root and graph data addresses stayed equal.

The first live capture finished before its Python reporter was loaded;
offline replay then caught missing actor receipts. Handlers saw the
second attack's HitFrame and return at 325/371 but the event sink
found two slots for the same form and rejected both. In graph sessions
58331 now retires the motion link and contact track, removes stale UI
rows and terminates the signal history. The old token is never reissued,
even for the same address. This is a generation boundary, not a claim
that every deactivation destroys a graph. Check the deleting destructors
separately.

**Integrated retest and cold transition.** Debug DLL
`eb826d618838e04857c3a049dc3cbf34b6f78208f1f538349b6eb11936056990`,
Replay `1ac6cdd45c410ebace49c6b8fc388afda322f90d4c79d3074141937d0a8980fe`.
`graph-lifetime` (898 frames, 710 signals, no drops): FF000802's
G17 retired at 219. WineDbg: `+acc340` through `graph.cpp:189`;
`cycleHorse` at `plugin.cpp:221,223,219` for refresh, disable and
enable. G19 started at step 1 on draw 239. Root T5471 changed clone
1757 → 10361, FF000803 stayed on G18 C5261 for 459 consecutive
updates. Both attacks on both horses passed the full replay including
one HitFrame and one return each. Camera exit at `motion.cpp:327`.

`Replay --graph-fixture` adds one event and one 0 → 21 transition
using HKSK GraphEditor, targeting nested state 1 and sharing FastReset.
The source is pinned to stock HorseBehavior (`4c8bb97e…`, 102528 bytes).
The result (`93821dbb6b2132c92c351cd127c8ab81fcc6986e95063a721c243e14d5e62246`,
102656 bytes) reopens and removing the additions reserializes to the
same bytes as the serialized control. 137/178 node offsets moved.
The independent index comparison normalizes node references and
condition identity before checking all other fields. All ten graph
tests passed, including missing retirement, stale generation, peer
replacement and missing post-rebuild receipt controls.

`graph-transition` (438 frames, 387 signals, no drops): a fresh
process loaded the candidate in disposable Data. `+6b61a0` from
`plugin.cpp:449` received `HLE_Attack2`. FF000802 entered state
21 on local event 141 at 49. FF000806 took original event 129 at
79. T954 → C13965 / C10281, binding 1, .1/.2 s bound durations,
5/12 blend samples each; return draws 129/159. This verifies shared
cold loading. [Screenshot](../screenshots/2026-12-24-graph-transition.png).

**Same-path replacement did not reload the behavior.** Same integrated
builds, software Vulkan, fixed step and temporary 1280×720 prefs.
`graph-replace-first` (FF000801/FF000806, 894 frames, 734 signals)
and `graph-replace` (FF000804/FF00080B, 894 frames, 777 signals)
started with stock loose bytes. At 19800 before the original function
ran, the first actor was disabled and had no manager. Replaced that
sandbox file atomically and verified its full candidate hash. After
recreation both graphs still held 141 event names (`+88 → +78 → +18`),
the same template and data. Both pairs completed all four stock attacks.

The second run verified 330 AE IDs, 58 RTTI tables and 71 slots.
`graph-replace.log` and `debug.lifetime` (identity tokens independent
of frame tokens): graph 7 was deactivated at 219 and destroyed at
220. At 237 the new wrapper 23 entered 63585 → 63844. The shared
project DB at wrapper+200 was token 12 throughout. 63455 saw state
4 at DB+168. Its initialization branch claims 2 → 3; this run skipped
63845. 63847 returned to `+bceb96` (cached call, versus `+bcd55d`
on initialization). Its call to 58340 (`+accb40`, return `+bdedf4`)
passed source 26 and a null root override. The clone took the original
root/data 8/9 from source+80/+88. 58464 (`+ad7fa0`, return `+bdee56`)
set graph 27 on the character. 39841 attached manager 28 and 58328
activated graph 27. In the debugger G17 → G19 at draw 239, peer G18.
No drops. All six modes replayed offline. Sessions ended at `+8f8de0`;
no sandbox, temporary INIs, loose HKX or merged files remained. The
iGPU model and ComfyUI stayed active.

**Lookup and binding maps.** Extended `graph-replace` on the same
`eb826d61…` / `1ac6cdd4…` builds (FF000809/FF000818, 896 frames, 766
signals, no drops). On teardown 58350/58352 cleared graph 7's event and
variable maps. Draw 237: 63844 called 63948 (`+be5b10`, return `+bde6dc`)
with `Behaviors\HorseBehavior.hkx`. The loader's slot 3 resolved to
`+be1770` (63873). At `+be5b53`, RAX was already source 27 with the
same +B8/+C8 tokens 13/14 and +128 static count 177 as both original
actors. 63847 passed it to 58340. WineDbg stopped at `+acd790` and
`+acd830` setting 13 and 14 on graph 29. These identities persisted
through assignment and both replays. The lookup already yields linked
data before the DB state check. Replacing the root alone would inherit
the old data, maps and node counts. Probe run with 333 IDs; added
the observed loader to the ledger for the next run.

**Private transition selection.** 59386 calls 59381 at `+af7b81`,
then 59382 at `+af7ba4` with a temporary hkArray of 16-byte choices.
The first two six-byte references each encode a state index, transition
index and machine index; the last word is the destination. For a single
unconditional 0 → 21 FastReset, substitute a call-local copy selecting
edge 0 instead of 4 for both references. Keep event 129, the original
graph, maps, variables and both shared transition records. The stock
records differ in event and nested destination (41 → 0 vs 129 → 1).
This changes dispatch for an existing edge, **not** the loaded HKX.

First `graph-private` DLL
`773f87d05845875085ac6f29b41c67078786a6ba6e84fabc4370bb974f00721e`,
same Replay/HKSK/PE. FF000800/FF000805: 918 frames, 735 signals, no
drops. WineDbg stopped at 59382 via `onApply` (`graph.cpp:249`),
`+af7ba9`, `onEvent` (`graph.cpp:258`) and `plugin.cpp:449`. The old
single-attack report failed with `Unexpected root changes` on two
attacks per horse. Replayed the saved capture in two intervals:
subject 49–195 then 291–371, peer 79–159 then 321–401. Subject
HitFrame at .883333 then .566667 s, peer .566667 s twice. The second
request deliberately targeted -1 and fell back to the original edge.
[Screenshot](../screenshots/2026-12-24-graph-private.png).

**Scoped retest.** `python3 HavokLiveEditor/research/actors.py --graph-smoke private --screenshot`,
DLL `d1cd06048fdde8af427c03d78b0ec854ea48f97eb303b3aa29a4be52d6132f57`,
Replay `1ac6cdd45c410ebace49c6b8fc388afda322f90d4c79d3074141937d0a8980fe`,
same HKSK/PE, software Vulkan at 1280×720. The panel now submits both test
requests through the interactive path. Only the matching serial's synchronous
notification can consume the private choice on the issuing thread, with a
generation and clone check. 334 IDs, 58 RTTI tables, 71 slots. WineDbg on
`SkyrimSE.exe.unpacked.exe` stopped at `+af6700` via `onApply` (`graph.cpp:250`),
`+af7ba9`, `onEvent` (`:259`), `replayPrivate` (`:430`, serial 1) and
`plugin.cpp:450`. R9D=129, R8 → one choice `(0,0,-1) × 2, 21`; shared
edge 4 still held event 129, state 21 and nested target 1.

FF00080A G17 C1717 used Attack1 binding 0, then rejected the invalid
target and used Attack2 binding 1. FF00080B G18 C5221 kept Attack2.
Same four draw intervals and receipt times as above, uninterrupted steps,
918 frames, 762 signals, no drops. Exit at `+8f8de0`, no remaining
sandbox, temporary prefs/INI or installed loose HKX/cache files. iGPU
model and ComfyUI stayed active. Seven saved modes replayed offline;
15 graph tests passed including wrong-map, wrong-actor, invalid fallback,
nested state and generation controls. [Italian manual](../docs/manuale.md) ·
[English manual](../docs/manual.md).

**Asset ownership (AE 1.7.104.0).** 63844 constructs a temporary loader
with 63889. Its slot 3 (63873) tries `.hkt` then `.hkx` via `+bc52e0`.
The 512 buckets at loader+60 index resource handles, not behavior pointers.
The loader stores 16-byte entries (next, owning handle), count +58, last
entry +68. For the project, 63959 also retains a handle at +70. 63872
can transfer non-project handles to the project's dependency array (+28),
zeroing the moved entries. 63453/63454 claim/finish this initialization
(DB+168: 0 → 1 → 2); 63455/63456 do the same for linking (2 → 3 → 4).
Remaining handles are released; the last-reference path can queue disposal
at `+bc8620`. Destroying the loader does not imply immediate eviction.

**Isolated fixture.** Same PE/HKSK, Replay
`6a0eabe5a0954799fac3df36e7dad7c53e69f6429558368738be1e9d8b180841`.
In disposable Data, `Actors\Horse\HLE01Project.hkx` → `Characters\HLE01.hkx`
→ `Behaviors\HLE01Behavior.hkx` (`ef8cc171…`, `1e7e15bd…`, `f0b9b454…`).
Same 141 events and 76 variables; renamed outer root for attribution.
The added RootBehavior edge uses existing input 134 `HorseIdle` to reach
21, nested 1, via the same FastReset as 129. The fixture checks readback
and byte-exact undo against the reserialized baseline.

First `--graph-smoke stage`, DLL
`d50d50666918e26de40e29fbcc3768421edf18380afd0673cf526b68a199897b`:
`graph-stage-inactive-fault.log`. The private source returned unlinked
at `+be5b53`. Rejecting after 63585 by returning false alone faulted at
`+acc393`: 63556 calls 58331 even for an inactive wrapper, and graph+98
has no active-node list yet. Clear the character reference via 58464
and release the wrapper's +208 reference via 57011 before returning false.

**Rejection retest.** Debug DLL
`1fb3113a7c7616e4a9826aeb45134cbeef3950a5ad4bf9b5e14af57cf68f6c99`,
same Replay/HKSK/PE. 353 AE IDs, 58 RTTI tables, 78 slots. Software
Vulkan, 1280×720. At draw 201, 32893 → `+5538fc` → `onBuild` → 63585
for FF000808. The loader had four resources and project handle 28.
DB 29 passed through states 0/1/2/3 at 63453/63454/63455/63456.
63845 linked source 26 (maps 0/0 → 33/32, static count 0 → 177).
58340 cloned template/data 35/36 into graph 37. The active horses
shared DB 12, template/data 8/9 and maps 13/14.

`graph-stage.log`: 58464 at `+ad7fa0`, RDX=0, via `onBuild`
(`graph.cpp:254`), `+553901`, `rebuild` (`:526`) and `plugin.cpp:663`.
Graph 37 and wrapper 24 were deleted at 202. Source 26 reached 58394
with flags 0 at 215 and cleared both maps. The initial checker looked
only at draw 201 and falsely reported a leak. The corrected replay
brackets the build and asynchronous disposal by requests and matches
the actual objects. `graph-stage.json`: four stock attacks on the
original graphs, FF000811 uninterrupted, 918 frames, 746 signals, no
drops. Final debugger stop `+8f8de0`.

Disassembly: 63463 looks up the resource. 63884 increments the handle
word at +C before assignment. 63531 atomically transitions `30000001`
to `40000000` on the last release and tail-calls 63529. 63532 claims
`40000000` → `70000000`, removes the entry and releases the Havok
resource at handle+28. On the delayed 58394 stop (`+ad1c70`) the stack
included `+c3cddf`, `+c3d78c`, `+c3c345`, `+bc6cf8`, `+bc88a8` (return
from 57011 in 63532) and `+bc7f11`. The 13-draw delay here is an
observation, not a reuse deadline.

**First `swap` attempt.** Same `1fb3113a…` DLL. The rejected source was
destroyed at 215. No second 32893 before the draw-291 notification:
FF00081A still had its original graph. The idle guard can skip a fixed
draw (the earlier `stage` capture shows an idle blend through draw 246;
the exact reason in this run is unknown). The debugger exhausted 300
stops, including 228 unrelated 37178 calls, before capture completed.
`graph-swap-exhausted.log`. Restrict 3D unload breakpoints to the lifetime
probes and allow up to 16 more draws for the idle check. A build itself
is never retried. Require a validated discard before install and an
active, model-bound replacement before requesting restore.

**Timing and feedback failures.** DLL
`4fb31e7e8aef113492218643ea57c2a6e7bca3ba055b1e4f749151e4b5598692`,
same Replay. `graph-swap-blend.json` shows FF000800 had a live headshake
blend for draws 196–224. All 17 checks correctly deferred; no build.
Allow 40 extra draws and use the outgoing manager's recursive update
lock (+A0). Its constructor at `+bc00b0` initializes +B0 but not +B4;
do not use that word as a generation-depth guard on this build. The
final restored manager had 30381 at +B4 while functioning normally.

DLL `632d907047393bd0c98c368eaeabdc72fd2f4e0c8c2a17440177923180e252f1`,
same Replay. `graph-swap-feedback.json`: FF000803 took the private
manager at 283. `HorseIdle` #134 started Attack2 at 341 and the graph
returned at 421. It sent #134 again at 422, 503, 584, 665 and 746.
The idle guard prevented restore. **Do not use this event for the test.**
The replacement fixture uses `IdleChairSitting` #132, absent from
spontaneous signals in seven checked captures. No IDLE records involved.

**Isolated manager swap and restore, 2026-12-24.** Same PE/HKSK,
Debug DLL `df290c2c0f1f129b4b143d5e1ba69ad858bff09652480c0e91a7e27d2bce41c5`,
Replay `08b08fd323150f6aa6867eb259527d8de02ae9653e3edbc276e09e05f58c596e`,
behavior `b18dd66911cf65396bc9851e8f8ff877a9f2977921770295ea0ed6b3263e390d`.
First run FF000801/FF000804 reached both replacements, but missed one
38048 snapshot: the interned string was `idleChairSitting`. Match the
notification case-insensitively and preserve its spelling. Continue
checking the exact authored name and ID on the actual state change.

Final `actors.py --graph-smoke swap --screenshot`, software Vulkan,
1280×720. 358 AE IDs, 58 RTTI tables, 78 slots. FF000814 retained
reference/process/model tokens 2/3/6. The rejected source was destroyed
at 215. Its address (token 26) was reused at 271 for an unlinked source.
32893 built a new wrapper through `+5538fc` and 63585. After validation,
the wrapper kept the `HorseProject` gameplay name. 32900 → 38047 →
39841 installed the manager; 63356 → 63586 → 58328 activated it.
WineDbg stopped at `SkyrimSE.exe.unpacked.exe+bcfdb0` (63596) through
`graphtrace::rebuild` (`graph.cpp:539`) and `plugin.cpp:667`. Both
replacements bound model 6 before releasing the previous manager.
63411 → 63758 → 58331 → 58394 retired each outgoing generation.

| Draw | Manager / wrapper / graph | DB / template / data | Maps | Trace |
|---|---|---|---|---|
| 49 | 4 / 5 / 7 | 12 / 8 / 9 | 13 / 14 | G17, #129 |
| 341 | 49 / 24 / 47 | 42 / 35 / 36 | 46 / 45 | G19, #132 |
| 571 | 59 / 52 / 58 | 12 / 8 / 9 | 13 / 14 | G20, #129 |

Private graph retired at 501, source at 509. FF000817 G18 kept its
original manager and shared stock template across all 749 updates.
Six attacks: binding 1, HitFrame .566667 s, returnToDefault 1.333333 s.
1,498 frames, 1,100 signals, no drops. [Screenshot](../screenshots/2026-12-24-graph-swap.png).
Separate `stage` retest FF000801/FF00080A: discard at 202, source cleanup
at 215, four attacks, 914 frames, 718 signals, no drops. Both sessions
ended at `+8f8de0`. No sandbox, temporary prefs or installed loose test
files remained. Nine offline modes passed, as did 27 graph tests.

### Engine-facing symbols and typed migration (AE 1.7.104, 2026-12-24)

`graph_trace.py` then `graph_sync.py` (Python Capstone) → `graph-symbols.json`.
Stock Animations BSA; same PE/HKSK, Replay
`59cb12a0c868140bb6e6eb9e67009a24d2ae71f0ec290d2f00208198e254dec7`.
413 IDs, 70 RTTI tables, 92 slots. 46 project inventories, 79 distinct
behaviors: 3,835 variable declarations (483 folded names), 303 character
properties (53), 9,428 event declarations (2,127), 3,698 event edges and
3,908 behavior clip triggers. 155 sync-point declarations including six
silent ones; two more silent without sync. `SyncLeft`/`SyncRight` on
Horse have both flags. 54 machines use sync start mode. On Horse, four
consume INT32 `iSyncSprintState` #49; `iSyncIdleLocomotion` and
`iSyncTurnDirection` instead bind `startStateId`. The latter name differs
from the engine's `iSyncTurnState`.

15908 initializes 104 fixed strings at +2B0…+5E8, including non-animation
names. `fixed_strings()` records candidate accesses for 62 via 11437,
short RDX slot loads and known direct calls or getter slots. At +6E27DC
through +6E291B four movement slots (310/318/558/560) converge on int
setter 32886. `iSyncSprintState` has both bool setter and int getter
sites. Never assign a migration type by prefix or by a single consumer.
`iGetUpType` and `iRightHandType` vary INT8/INT32 by file, `IsBashing`
BOOL/INT32 and `test` INT32/REAL. `wolfbehavior.hkx` contains `IdleStop`
#28 and `idleStop` #54. Preserve both authored IDs; a folded name alone
is ambiguous. Folder membership is not proof of active ownership.

37982 initializes the actor graph. 37984 constructs 12 channels; 63360
and 63386 filter and reset them. Verified poll slot 1 on all 12 RTTI
tables. Horse binds Speed, Direction, TurnDelta and bHeadTracking.
DB +70/+98 resolves variable words via 63557 and 63851; +A0/+C8 resolves
event names via 63591; +D0/+E0 maps IDs back to names in 63583. The
actor getters 38050/51/52 reach 419342/43/44. The bounded cache can
append via 419345 on a miss and fall back to wrapper reads when full.
32884 → 63616 → 63637 resolves a vector through word → quad slot and
exposes xyz. Character property `SaddleOffsetBoneWeights` is a reference,
not part of the word transfer.

`actorresponse.txt` (`656ddb7a…`) maps 88 names, 72 present across the
creature folders, 18 on Horse. `playercharacterresponse.txt` (`e6614c99…`)
has 13 entries plus ActorResponse fallback. #132 maps to ChairEnterHandler
in the actor response file and PlayerChairEnterHandler for the player.
Only use it as an inbound test notification. Require no echo to the actor.

**First `sync` capture.** DLL
`2a3a588c85297984edadfc901eae12cc6205b0c67830f5201d364230298e3faf`,
Replay `a6dab87031918ad6a3e857a6938b7f894cc0d0b763a0083999622b6bc05fc0a9`.
FF000802/FF00080F passed the swap checks; analysis stopped at the then
missing `verify_sync` import. Passive caches had nine names initially
but eight on both rebuilt managers: `bInJumpState` absent. A receipt at
seq 1670 without a horse frame was the player's `PickNewIdle` (JSONL);
save the form for each receipt. Added before/after snapshots and holder
reads, probing `bInJumpState` first.

**Scalar sweep.** DLL
`dce9119bd8ff62f3bcf9aebda59191687b7944bf1c6436042510d523d79a01fe`,
Replay `59cb12a0…`. `graph-sync-pose-fault.log`: FF000804/FF000806
reached both stock inputs, then a worker faulted before any 32893 stop.
63589 → 63568 → 63856, `+bdfab7` read [RDX+70] with RDX=880 (index
17, null transform array at +130). Cause unresolved. Same-build retry
FF000809/FF000810 passed, G18 → G19 → G20, peer G17, 1,498 frames,
3,298 signals, no drops. All 450 typed scalar reads agreed. `bInJumpState`
appeared at word 65 on demand. The audit itself fills the 40-entry cache;
do not treat those extra entries as natural engine demand.

**XYZ and final `sync` run.** DLL
`071013c76fb191aab1b929f9ca5f0e329513ba574dd166415c976b491dacbd0c`,
Replay `59cb12a0…`. First run timed out at draw 544 (310 seconds;
`graph-sync-xyz-timeout.bin` and `.log`), after four good XYZ reads.
Retry FF000800/FF00080A faulted before the build in another worker
(`+2fdda9`, RBP=1, caller `+78994e`, `graph-sync-xyz-worker-fault.log`).
Restrict the 63591+DE break to the synchronous notification after
38048 and delete it on each match. This reduces unrelated stops; it
does not establish the cause of the two worker faults.

`sync-selective.txt`, `graph-sync.{json,jsonl,log,png}`: software Vulkan,
1280×720, 900 s allowance. FF000802 G17 → G19 → G20; FF000803 G18.
Discard at 201 (declared INT32, expected REAL, candidate remained 0.1);
transfer at 271, restore at 501; sources destroyed at 215 and 509.
`SkyrimSE.exe.unpacked.exe+bcf76e` via `+bc0cee`, `+554260` and
`animation::replay` (`plugin.cpp:453`), RSI wrapper 25, EDI=84 hex,
draw 341. No #132 echo. Six attacks, FastReset 5/11/5 measured weights
on A and 5/5/5 on B, unchanged HitFrame at .566667 s. Six audits:
456 variable links, 450 scalar reads, 18 XYZ components including
nonzero values, 24 channel checks, 846 event links, 72 horse receipts.
1,494 frames, 3,366 signals, zero drops. Stop at `+8f8de0`, sandbox
and temporary INIs removed. 39 graph tests and all ten offline smoke
modes passed. With the workspace inventory helper `.opencode/skills/skyrim-havok-runtime/scripts/creatura.py`,
`HorseProject --capture build/havok-live/graph-sync.json` resolves HLE01
only on FF000802:G19. In `graph-bear.json` both actors have BearBehavior
as root and observed nodes in QuadrupedBehavior. The inventory check
rejects the different same-path hash from `graph-transition.json`.

**Offline follow-up, 2026-12-25.** Same `graph-sync.json`, no new
game run. `actors.py --graph-smoke sync --offline` and 39 graph tests
passed. The six channel audits precede motion: `Speed` and `Direction`
are zero there. Group `debug.frames` by graph generation, resolve word
indices by name in the owning file and decode REAL words as float32.
On A the nonzero `Speed` and `Direction` windows span draws 50–129,
342–421 and 572–651 (G17/G19/G20). `HorseSpeedSampled` first becomes
nonzero and `iSyncIdleLocomotion` first becomes 1 at 51/345/573, **1/3/1
draws** after speed onset. On B (G18), `iSyncIdleLocomotion` starts at
81/373/603, one draw after speed onset each time. This is an Attack2
observation, not a paced gait or evidence that `blendFast` caused the lag.

Next: sample channels inside the active window as well as at entry.
Compare selector onset relative to speed onset on a controlled course;
probe nonzero locomotion channels and state selection before
extending swaps to another creature. Keep paired clips and mid-clip
migration separate. See the workspace's `.opencode/skills/skyrim-havok-runtime/SKILL.md`.

### Character-rooted graph resolution (AE 1.7.104, 2026-12-25)

Replay `1279b0cf…`, HKSK `d59b780d…`, same PE. `--graph-project` on
the project HKX follows the stored character path and its rig, slot
order and behavior filename. Walk reachable objects by reference via
`HavokEdges.Of`; resolve each `hkbBehaviorReferenceGenerator` against
the project directory, not the referring file. Record source path,
object offset and target. `--graph-actor` follows the winning direct
NPC and sex-specific RACE path; `023ABE:Skyrim.esm` resolved to
`meshes/actors/canine/wolfproject.hkx`, not DogProject. See the
[mod commands](../docs/graph-debugger.md#project-resolution).

First pass rejected legitimate `..` in the shared kill move slots.
Normalize within the virtual `meshes/actors` namespace. Rebuilt stock
coverage and symbols (previous `graph-{coverage,symbols}-by-folder.json`
retained): 46 projects, 75 reachable files, 3,692 variables, 287
properties, 9,241 events, no folded-name collisions within a file.
All four cross-file type variants remain. The old folder scan included
unreferenced cow LOD and boar graphs and missed `canine/behaviors wolf/`.
Wolf's declared root `2264fcf2…` has `IdleStop` #28, **not** #54;
the collision above belongs to `canine/behaviors/wolfbehavior.hkx`
(`0156b9a7…`). Wolf's `ForwardLocomotion` uses #10, dog's #9. These
are authored links, not observed dispatches. The new lookup also read
`New Mount.hkx` with a loose `ModGraphs` entry and archive rig, without
a cache or stock project registration. Missing entry and cyclic reference
were rejected. Custom plugin activation and structural replacement of
arbitrary mod graphs are not proved by these offline checks.

**Character binding check.** Replay `94a8972c…` resolves each clip path
against the project directory and joins it to the character's ordered slots,
including generators reached through references. The 46-project scan found
4,299 generators with one matching slot and an available file apiece across
75 graphs. This checks paths, not track or skeleton compatibility. A loose
`Mod1.hkx` without a character slot remained unbound. The separate `New Mount`
project resolved Idle to slot 4 in the archive. Re-indexed the archived bear
and horse smoke captures after matching behavior hashes and node offset order:
559 and 1,616 resolved active clip observations respectively agreed with the
character slots. A wrong binding in the bear's referenced graph was rejected.
Loose slot HKX are hashed and checked again at staging. `stage`, `swap`,
`sync` and `course` now index the private project from its own character
and compare rig identity and ordered slots before launching.

### Locomotion after isolated graph replacement (AE 1.7.104, 2026-12-25)

```bash
python3 HavokLiveEditor/research/actors.py --graph-smoke course --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke course --offline
```

Same PE, 413 IDs, 70 RTTI tables, 92 slots. `course` requests 37893
from `graphCourse` at fraction 0.6, matching RCX/RDX to two distinct
horse/target pairs. Neither actor gets a curve edit or variable transfer.
Both rebuilds require zero `Speed` in addition to the idle guard.

**First run rejected** (`build/havok-live/course-01-turn-only/`, DLL
`f2705144…`, Replay `6c005ba9…`). Both calls at draw 321. FF000811
G17 → G21 → G22 had 78 nonzero `TurnDelta` frames, but `Speed` and
`iSyncIdleLocomotion` never rose; FF00081D G18 moved. No valid paired
comparison. The two targets spawned at the same XY and the horses
settled about 114 units apart. A path request or turn alone cannot pass.

**Staggered starts** (DLL `cc97d207…`, Replay `94a8972c…`, HKSK
`d59b780d…`). X −1700, Y 1320/1110, targets 1975/1800. Software Vulkan
reached both path stops but timed out 600 s after the second one
(`graph-course-02-timeout.log`). No new JSON. The dedicated prefix was
clear; raised the stop allowance to 900 s and retried with default Vulkan.

**Passed**, `build/havok-live/graph-course.{json,jsonl,log,png}`. WineDbg
stopped at `SkyrimSE.exe.unpacked+6a9950` twice via `Actor.h:985` and
`graphCourse` (`plugin.cpp:226`), then at `+8f8de0`. FF000802 → FF00081D
at draw 321 and FF000804 → FF000820 at 411. A discarded the candidate
at 202, installed at 272 and restored at 947: G17 → G21 → G22. B kept G18
and its stock template, also observed on A before install and after restore.
The initial replay incorrectly assumed audit and graph always had the same
draw. At draws 321 and 1042 the task ran before that draw's update. Join
the latest preceding frame by `order` (at most one draw old), checking
owner, wrapper, slot and exact bits. All 14 audits passed, 56 channel
comparisons, 2,166 frames, 6,225 signals and no drops.

| Actor | Speed / sampled / selector onset | HorseLocomotion → HorseIdle receipts | Nonzero Speed audits (draw: units/s) | Active frames / forward blend checks | XY travel (units) |
|---|---|---|---|---|---|
| A private | 346 / 346 / 346 | 346 → 595 | 401: 125.03, 501: 123.87 | 249 / 248 | 468.83 |
| B stock | 431 / 431 / 431 | 431 → 781 | 501: 125.10, 641: 124.71 | 350 / 349 | 504.40 |

Different endpoints, no relative speed inference. `Direction` stayed zero;
A's `TurnDelta` was +2.295 at 401. All 597 observed positive forward blend
inputs matched the previous effective sample. Independent HKSK replay:
6,508/6,508 state matches, max error 0; 47,959 MOVT reads without edits.
51 graph tests and all eleven offline modes passed. Game and debugger
exited; sandbox and temporary INI removed. Zero selector lag here does
not explain the attack-only lag.

### Attack input versus entry blend (AE 1.7.104, 2026-12-25)

```bash
python3 HavokLiveEditor/research/actors.py --graph-smoke blend --screenshot
python3 HavokLiveEditor/research/actors.py --graph-smoke blend --offline
```

`blend` (HLEJ mode 11) uses the same `HLE01Behavior.hkx` and typed
`blendFast` transfer as `sync`, but sends `attackStart_Attack2` #129
to both horses on all three passes. The extra #132 edge is still present.
Debug DLL `51a7ae195dbdbeaee471c48452f9c730863f093ee19eb1c7bc46a348190b5c97`,
Replay `8d627f1b3f800f630e97e2c54c914bbe77988b3a79f1bbf9ff2230af1f11364d`,
HKSK `d59b780d…`, 416 AE IDs, 70 RTTI tables, 92 slots.

`build/havok-live/graph-blend.json` SHA-256
`22a1f525feee84be2cf50d31d5f8640ad6e8e0e3ad7f120da1e6273fd8c64f43`.
FF000815 G17 → G19 → G20; FF000819 G18 uninterrupted. Discard, install,
restore at draws 201, 285, 502. WineDbg stopped at `SkyrimSE.exe.unpacked`
`+0xbcf76e` (63591+DE) via `+0xbc0cee`, `+0x554260`, `animation::replay`
(`plugin.cpp:566`). The middle attack on A used wrapper 25, EDI=0x81.
All six wrapper IDs agreed with the root dispatch. Six complete audits,
72 horse receipts, 1,492 frames, 3,291 signals, no drops.

**First replay rejected: apparent 79-draw attack.** On A's private graph,
the state change at order 2300 preceded draw 341's update (order 2304).
Draw 340 was the last idle frame. Speed rose at 341, selector at 344,
HitFrame at 374 and return at 420. On B, 38048 at 371 reached the wrapper
and root at 372. Use the ordered idle frame to count animation steps;
require consecutive graph steps and draws, notification between that frame
and dispatch, and match the resolved wrapper input to the actual dispatch.
Replay of the same capture then passed without changing the clip clock.

**Same-build controls.** Repeated `sync` and `swap` under WineDbg; prior
captures are in `build/havok-live/pre-blend-20261224/`. The `sync` replay
also exposed the render boundary between wrapper and root: A's first
notification and wrapper lookup were at 49, root dispatch at 50. Require
`last idle ≤ notification ≤ lookup ≤ dispatch ≤ last idle + 1` where
lookup is probed, matching actor, wrapper, spelling (case-insensitive)
and local ID. All three captures passed offline with those checks.

| Mode (JSON SHA-256 prefix) | A / B | A private input | FastReset on A (s) | Selector lag A / B (draws) |
|---|---|---|---|---|
| `swap` `b09ba830…` | FF000809 / FF000818 | #132 | .10 / .10 / .10 | 1/1/1 · 1/1/1 |
| `sync` `38b22868…` | FF000803 / FF000805 | #132 | .10 / .20 / .10 | 1/3/1 · 1/1/1 |
| [blend](../screenshots/2026-12-25-graph-blend.png) `22a1f525…` | FF000815 / FF000819 | #129 | .10 / .20 / .10 | 1/3/1 · 1/1/1 |

At 60 Hz, `Speed` first rose on step 1 in every attack. At .10 s its
first four values were 2.1193, 7.4174, 14.3051, 21.1927 units/s; at
.20 s they were 0.5629, 2.1193, 4.4703, 7.4174 for **both** inputs.
`iSyncIdleLocomotion` reached 1 on step 2 vs 4. The extra two draws
followed the longer entry blend, not the choice of #132. All 18 Attack2
receipts for HitFrame were at .566667 s and all 18 returns at 1.333333 s
(binding 1). This does not establish a general speed threshold.

Each run ended at `+0x8f8de0`, with the stock graph restored, no dropped
signals and the temporary Data and INI removed. All 12 offline graph modes
and 86 research tests passed. The Release build
`8f88d9f2…` linked with both SKSE exports and no external managed runtime.

### Angled course and actor direction (AE 1.7.104, 2026-12-25)

`--graph-smoke angle` (HLEJ 12) uses the `course` rebuild, path fraction,
stagger, audits and restore. Capture the two XY pairs from RCX/RDX +0x54
at 37893, not from intended spawn positions. Compare displacement between
adjacent active steps with graph and sampler direction. No speed edits or
variable migration.

**First run rejected** (`build/havok-live/angle-01/`, DLL `49aed4d7…`).
Spawning at X −1825 with targets at −1510 did not produce the requested
diagonal. At draw 321 FF000807 was at (−1821,1355), FF00080D at
(−1900,2078). A only moved for 49 speed updates, between channel audits.
Both path stops were real but the run failed `No moving channel audit`.

**Static evidence.** Slot 1 of 207557 points to 38325, which calls 42777
and stores the float at channel +0x18. One branch returns the previous
value; the other calls 37960 → 39877 through Actor +0xf8, process +8,
float +0xb8. The latter path wraps radians using 2π (`+0x17ed6a0`) and
multiplies by 1/(2π) (`+0x191c7ac`). The code compares against .25, .75
and .5. These comparisons do not establish which path was taken. The
stock horse binds REAL `Direction` #45 to `BSSpeedSamplerModifier.direction`.
The 0.001-turn exclusion around forward in the report is a measurement
filter, not a game threshold or a change to the sampler.

**Second run: diagonal travel on both, non-forward input only on A.**
Use the straight-course starts. Just before each request, move only its
temporary chicken target by setting its position to the horse's current
position plus (175,550,0). WineDbg confirmed both offsets at `+0x6a9950`
via `graphCourse` (`plugin.cpp:277`), FF000812 → FF000818 at draw 321 and
FF000815 → FF000835 at 411. Final stop `+0x8f8de0`. A discarded, installed
and restored at 201/271/946 (G17 → G21 → G22); B kept G18. 2,166 frames,
6,163 signals, no drops. Both selectors and sampled speeds rose at the
first positive Speed update.

| Horse | Locomotion → idle draws | Active / blend checks | Travel; net active XY (units) | Bearing from +Y | Moving updates with TurnDelta ≠ 0 |
|---|---|---|---|---|---|
| A private | 362 → 632 | 270 / 269 | 525.45; (+113.08,+487.08) | 13.07° | 180 |
| B stock | 427 → 773, 851 → 861 | 356 / 354 | 554.78; (+68.79,+511.42) | 7.66° | 102 |

During braking on A (617–624), `Speed` fell from 116.931 to 64.431.
Graph #45 and the state-60 sampler agreed on .5 turns. #53 received
124.771 → 120.243; the forward blend consumed all eight values on
618–625, including the last one after `Direction` returned to zero.
B stayed at zero. All 14 channel audits passed **at zero**; none fell
inside that interval. This is neither sustained strafing nor evidence
that replacement caused the difference. Next, repeat on the same path
with each graph and schedule an audit at the first non-forward sample.
Record its actual order relative to the next graph update.

`build/havok-live/graph-angle.json` SHA-256
`5ba884eee7e99c4df235ceb6398bd6078bc990affa89b082e72c23b01b55e341`,
JSONL `c18a34e0…`, log `eccb84c5…`. Debug DLL
`70f7296cdb95c2628d8d9250aba6e7b5f08fd28c4ad8e83f14bfd7d652c8577f`,
Replay `f3ea4aafa544c6db498f149cd336f0db40e4673d45c32fc51ba143685ac17323`,
HKSK `d59b780d…`. Independent replay: 6,508/6,508 state matches, max error
0, 45,154 MOVT reads without edits. Verified 419 IDs, 70 RTTI tables,
92 slots, 90 research tests and all 13 offline modes. Recheck with
`python3 HavokLiveEditor/research/actors.py --graph-smoke angle --offline`.

### Character slot order in game (AE 1.7.104, 2026-12-25)

`--graph-smoke slots` / `slots-stock` use the same HLEJ mode 1 and two
EncHorseGrey actors. Only the two digits at file offsets 2217 and 2241
change in `meshes/actors/horse/characters/horse.hkx` (4,576 bytes).
The shared character hash changes from `84ee4e18…` to `d40ea3d2…`;
project, 53-bone skeleton, `HorseBehavior.hkx` (`4c8bb97e…`) and all
animations remain in the archive. Check all 51 slot paths in order and
all 65 generators against the character. Slots 0 and 1 exchange places.
The SHA-256 of the compact JSON array of stock slot paths is `3e168535…`.

Debug DLL `70f7296c…`, Replay `f3ea4aaf…`, HKSK `d59b780d…`, 419 IDs,
70 RTTI tables, 92 slots. WineDbg stopped at `SkyrimSE.exe.unpacked`
`+0x6b61a0` (38048) with `attackStart_Attack2` via `animation::replay`
(`plugin.cpp:575`), then at `+0x8f8de0`. Use both JSON and JSONL for
receipt attribution by sequence.

| Cold capture (JSON SHA-256 prefix) | A / B | Binding | Steps checked | Actor receipts |
|---|---|---|---|---|
| `graph-slots` `7584c38c…` | FF000804 G17 / FF000805 G18 | 0 / 0 | 160 | 25 |
| `graph-slots-stock` `9c07273a…` | FF000800 G17 / FF00080E G18 | 1 / 1 | 160 | 26 |

Both runs shared one template between independent clones. #129 selected
root state 21, nested state 1. All four live Attack2 controls retained
the 1.333333 s duration and `SoundPlay.NPCHorseAttack` annotation. HitFrame
arrived at step 34 (.566667 s), return at 80. The nested state is not
the binding index. This checks an existing race with a changed character.

**Live `rebind`**, same binaries, HLEJ mode 8 like `swap`. Change those
two digits on the isolated `Characters/HLE01.hkx` only (`1e7e15bd…` →
`9f8fd931…`). Before launch reopen all three private files through
`--graph-project`; require the original skeleton and every other slot
unchanged. `graph-rebind.json` SHA-256 `ecabd78eabc1e30be74857e8a1ae10e54217c878775fa8697e529747d355f21a`.
WineDbg: `graphtrace::rebuild` (`graph.cpp:706`) → 32893 → `onBuild`
(`graph.cpp:300`) → 63585 with `Actors\Horse\HLE01Project.hkx`.
Discard at 227, install 271, restore 502. FF000805 G17 → G19 → G20
received inputs 129/132/129 and used bindings **1/0/1**. FF00080A G18
kept binding 1. Checked the live control against the active node for
480 steps, 63 horse receipts, selector lag one draw throughout. No
drops in 1,496 frames / 969 signals. The private source was released.

**`camera`**, DLL `de10cefba4f48bfbead9f3ac12db5f22d3b0a88bcbee0c712173b490d4d15bed`,
Replay `b5b44abd…`, `graph-camera.json` `0de21c1d…`. FF000803 G17 → G19
→ G20; FF000835 G18. Discard/install/restore 202/291/501. During the
private attack, `inspector::drawn` → `+0x8f8de0` at 351, `+0x8f8f40` at
397. The camera's active state matched slots 9/9/9/0/9/9 at the six inputs.
First replay queried a graph key on a camera row. Filter map releases
before comparing graph tokens. Same capture then passed (480 Attack2
steps, bindings 1/0/1 vs 1/1/1, 73 horse receipts, 1,494 frames,
1,155 signals, zero drops).

### Loading a save with a private graph (AE 1.7.104, 2026-12-25)

**First run rejected** (`build/havok-live/world-01/`, `graph-world.json`
`f3d04d22…`, DLL `c3dedb78…`). The disposable mapped-session build saved
after installation, then loaded without restoring. WineDbg verified
`worldTrial::run` → 35727 and 35728 (`+0x6227f0`, `+0x622f30`), singleton
403340 and matching name `HLEGraph54f0ad08af204d57`. FF000806 G17 → G19,
FF000814 G18. All four pre-load attacks passed. SKSE messages 2 → 3,
success, capture stopped. **A still had the private root** at 60, 80,
110 and 180 presents after load. The first fixture only sent the stock
attack to stock roots, so only B received it. This disproves automatic
restore on same-process load. It says nothing about a fresh process.
The temporary save, co-save and INI were removed.

**Explicit recovery passed**, `--graph-smoke world`, HLEJ mode 14.
DLL `284ff13d6f2dbcbb27a4f21a13eedae07b4ce0b142f4efd0de945d88063d9802`,
Replay `b159d7ca…`, `graph-world.json` SHA-256
`e39019d9e34e0adbfbd30b510e4f765f45c1944741ee9d4d3a0fc568b4707779`.
FF000808 G17 → G19 at draw 271 after discard 202; FF000812 G18.
320 pre-load Attack2 steps and 53 horse receipts. WineDbg matched
`HLEGraph355bb91d45724919` at 35727/35728 (316/481). 958 frames,
898 signals, no drops. SKSE messages at orders 1838/1839 closed the
old trace. Present continued; later phases count presents after load,
not the frozen draw counter. Reacquire both disposable forms and inspect
their single active graph under the current manager lock each time.

At phases 80/110, Attack2 was in root state 21 on both actors at
0.3167/0.8333 s. Bindings **0/1**. After idle, explicit restore at order
1848 switched A's manager 49 → 53, graph 47 → 55 and cache 52 → 57
(WineDbg tokens); B kept 18/21/23. Both now shared template 8. At
260/290 the same inputs played on **1/1**, then both returned to idle.
No new trace generation was issued. The experiment requires this exact
same-save fixture; do not identify arbitrary actors across saves by
dynamic form ID. The save driver is excluded from in-process releases.

Same-day repeat with the mount guard (`c3a88635…`), `graph-world.json`
`cea0e149…`, prior pass archived under `world-02/`. FF000806 G17 → G19
and FF000810 G18, 956 frames, 797 signals, 52 horse receipts, zero
drops. Same 0/1 → 1/1 across recovery; both live and offline passed.

### Synchronized mount and dismount (AE 1.7.104, 2026-12-25)

`--graph-smoke mount`, HLEJ mode 15, 425 IDs, 72 RTTI tables, 95
dispatch slots. Vtable 232610 slots 4/5/7 → 63048/63050/63049;
`+bb0964` checks the word at +128, +50 holds the child clip, +70
the instance (RTTI 205145). Only compare scene identity during active
overlap. Project indexing resolves the child independently on each rig.

First run `mount-01/` (`594b3b59…`, JSON `f2e5c8ba…`) captured all
three tracks before the verifier was installed. FF000802 G17 → G19
→ G20, FF000807 G18. `PairEnd` preceded horse deactivation by 11
updates. Added the same preflight used for replacement to the test.
Second run loaded the older four-probe verifier; replaying the saved
six-probe capture with the matching verifier passed.

DLL `c3a8863552f7343d6bfc5b3774014e2f56f138ab66116895c5c9a9b028808966`,
Replay `b159d7ca…`, `graph-mount.json` SHA-256
`b989d348bbaf3dc478d7bacf8e13b31f506bbb6710e4fffb68568aa7c7b9fc2b`.
FF000811 G17 → G19 → G20, FF000818 G18, discard/install/restore
201/272/946. 2,176 frames, 1,790 signals, zero drops. WineDbg:
`graphtrace::activateMount` (`graph.cpp:617`) → 19796 at `+2f11b0`
on 341/621 with the player. Three activations at `+bb0910` per action,
three corresponding releases at `+bb0b90`. Final stop `+8f8de0`.

| Action | Horse sync / child | DefaultMale sync / child | FirstPerson sync / child | Horse / each rider samples |
|---|---|---|---|---|
| Mount | 52 / 29 | 1656 / 1294 | 869 / 739 | 102 / 91 |
| Dismount | 53 / 28 | 1657 / 1277 | 870 / 725 | 152 / 129 |

Both `0_master` files use the unprefixed support role with root motion;
horse `2_` leads without it. Static synchronized indices were −1. All
three active tracks shared one scene per action; overlapping clocks
agreed within one 60 Hz update. A rider's graph may activate before its
first observed clip sample. Use the actual graph clocks, not the last
player receipt's sequence, which can remain stale while mounted.

`MountBehavior` 27 → 37 (#60) at 342, 27 → 38 (#58) at 621.
`PairEnd` (#35) restored state 27 at 433/762. Both player graphs
deactivated their synchronized nodes then; the horse did so at 444/773.
`bIsSynced` covered all 254 horse samples, never B. The shared preflight
returned mask 23 during each scene. At 621 the interaction bit alone
blocked a rebuild despite no active synchronized clip. At 902 it returned
zero. This is a refusal check and quiet recovery, not mid-scene migration.
Next: add an authored nested state with a reachable modifier, check its
event on cold load before validating a larger private graph.

### Engine-facing graph names (AE 1.7.104, 2026-12-25)

`graph_sync.check_sync_names` verifies 15908 → `bIsSynced` (literal
RVA 1804388), FixedStrings 400281 +578. At 37356+20D and 39002+108
(`+67c58d`, `+6e1da8`), `11437` returns the string table and `lea rdx,
[rax+578]` selects the name for holder slot +90 (38050 on Character).
37988+CC (`+6b149c`) passes that name to wrapper bool reader 63613.
If false, the wrapper path also checks `bSpeedSynced` (+580) then
`bDisableInterp` (+588) while the previous value is false. These are
static accesses; not all three paths necessarily run in a given scene.

Across 75 reachable stock creature files, 53 of 484 distinct variable
names match this fixed-string range; 59 match the range, actor setup or
channels. This is a lower bound on possible dependencies. `bIsSynced`
is BOOL in 40 files at 16 different local IDs. Horse #36 binds
`MountSynced_IsActiveMod` and `DismountSynced_IsActiveMod` → `bIsActive0`.
`bSpeedSynced` occurs in two files, neither the horse. No exact literal
for `blendFast` or `iSyncTurnDirection`; do not infer a rename is safe
from an absent literal. See [name guidance](../docs/graph-debugger.md#which-names-can-i-change).

First probe (`graph-mount-03-receiver.log`): FF000810, `+6e1da8`,
RCX actor+38, RAX 14219DF30, RDX 14219E4A8 → `bIsSynced`. Probe rejected
the receiver because it inspected holder+90 rather than vtable+90.
Retry inside the synchronized interval and check the returned BOOL.

**Engine read confirmed.** Same DLL `c3a88635…`, Replay `b159d7ca…`,
`graph-mount.json` `be272c17d760bd57acd2fc75902c1fdf524e1a7d277bf49dedad9df5fa52056a`.
FF000815 G17 → G19 → G20; FF000819 G18; 201/272/947. WineDbg
`+67bbc0` → `+67c58d` on draw 342, holder vtable 207892 slot 18,
name `bIsSynced`; `+67c594` on the same stack returned AL=1 and
output byte 1. The private horse graph also reported true. Both
paired actions and recovery passed, 2,174 frames, 1,675 signals,
no drops. Only the actor read was confirmed in that probe window.

**Separate static consumer.** 5295+0D interns `bIsSynced` into 402604
independently of 400281. 32749+139 loads that name for the bool call
at `+54b6c0`. Similarly 32797+436 interns `PairEnd` into 402617
and 32797+228 loads it for notification slot 1 at `+54f33f`.
`check_sync_names` verifies both initializer and consumer sequences.
The short 11437 scan is not exhaustive. 433 AE IDs, 72 RTTI tables,
95 dispatch slots.

### Creature name cross-check (AE 1.7.104, 2026-12-25)

Using the same unpacked PE (`30af638e…`), 46 character-rooted creature
projects (75 files) and the union of DefaultMale, DefaultFemale and
FirstPerson (32 distinct files). Five variable names occur in **all 46**
creature projects: `bAnimationDriven`, `iState`, `IsAttackReady`,
`iSyncIdleLocomotion`, `Direction`. `bIsSynced` occurs in 31 projects.
These are frequencies, not mandatory fields. `iState_` is a prefix
(`+be236e`); its suffix comes from the movement type. Other names outside
the 104-slot scan include `FootIKEnable` and `bLegCastResults` (holder
reads `+54b6e0`, `+54b700`), `IsAttacking` (63613 at `+7ddb5a`),
`bWantMountedWeaponAnims` and `iWantMountedWeaponAnims` (32885/32886 at
`+73ce81`/`+73ceac`). `iIsInSneak` has both int writes and a bool getter;
the control graphs add type variants. These are static sites.

The 88 actor routes and 13 player routes (four overrides, nine additional
tags) resolve to the 93 RTTI classes in the earlier HKSK census after
accounting for two differences between factory key and class. Slot 1
RVAs on this build: `StopHorseCamera` → `StopHorseCameraHandler` →
`StopMountCameraHandler` +7ce260; `RemoveCharacterControllerFromWorld` →
`RemoveCharacterControllerHandler` → `RagdollStartHandler` +7ce940.
`preHitFrame` maps to `AnticipateAttackHandler` +7ccd50. This establishes
the stock mapping and class locations, not live handler dispatch.
`SoundPlay`, `SoundPlayAt`, `SoundStop`, `SoundRelease` and
`SoundAnimationEnd` are compared separately at +1f5043…+1f5067.
`PairEnd` and the conditional `PairedStop` notification use holder slot 1
at +54f33f and +54f370. The latter also has a response route.
Offline validation: 107 research tests passed. Next for the catalog:
trace a real audio consumer with a nonempty payload and compare against
the event receipt and the sound descriptor selected by the winning data.

### Combined mount rig (AE 1.7.104)

Offline, use Replay `--paired-layout` on the animation and two character
rig paths from `--graph-project` in the stock archive. For example:

```sh
dotnet HavokLiveEditor/research/Replay/bin/Release/net9.0/Replay.dll "$DATA" --paired-layout \
  'meshes/actors/sharedkillmoves/human&horse/paired_mount.hkx' \
  'meshes/actors/character/character assets/skeleton.hkx' \
  'meshes/actors/horse/character assets/skeleton.hkx'
```

Mount `74d1a29106b938a3719b51bd8bff20a9b60ad59e5eb3d51062c7bd488a7ab9c9`
and dismount `5391841b2b78d08dcd39d549f40a8bacfce3503efdde7cf0d43c8c461de20b0e`
both bind to `PairedRoot`, empty map, 159 unique transform names:
`PairedRoot` 0, `2_` 2, `NPC` 55, 100 unprefixed and 56 partner
tracks excluding the three roots. 99 match DefaultMale or DefaultFemale
(both list mount/dismount slots 1294/1277); 83 match FirstPerson.
`SaddleBone` is unprefixed. After removing `2_`, 51 match the horse;
`Horse` and four platform tracks are extra. The two project rigs supply
hierarchy and reference poses for matched bones; use file order and
inspect fallback parents for extras. This is not a trace of engine parenting.
The three live synchronized generators represent two actors and one shared
animation per action. Keep combined clips outside single-rig replacement.

### Nested attack probe (AE 1.7.104)

`--graph-smoke branch`, mode 5, cold loose HorseBehavior SHA-256
`7af44d4495cf3120818194c34a347b28f2b1439fc3d0996b44cb94ab9082fc1e`.
Replay `1645af1b…`, DLL `c3a88635…`, `graph-branch.json`
`438e99cca45b8633f3ca30b238b36fc40cd7cea9e468a8e78e885aa562f08145`.
`GraphFixture` adds an edge with the original FastReset effect, nested
state 2 in `Attack1Behavior`, modifier generator and deterministic
`BSEventEveryNEventsModifier` over the same Attack2 generator as state 1.
Read back and remove all additions, comparing to the reserialized baseline.
Only this disposable stock fixture repurposes `cannedTurnStrafeLeft90`
(#46, no stock edge or response) to measure emission without changing
the private symbol layout.

FF000800 G17 input #141, FF00080D G18 #129, shared clip template,
distinct clones, 80 control samples each on slot 1. Draw 82: HitFrame
#25 dispatch orders 305–308, #46 orders 309–312, one actor receipt each.
B received only the ordinary hit at 112. First verifier incorrectly
required the modifier to disappear at `returnToDefault` (128).
Root state 0 coexisted with nested state 2 and its child through 139;
both new nodes were gone at 140. Replay now checks all 91 active samples
against the 0.20 s outgoing blend and rejects leakage onto B.

`--graph-smoke branch-private` mode 16, private behavior
`59746c4ca366d9f63e1e9b4483c0fb4d6751f37261d85b57a0525d70a1dd9c0b`,
DLL `fb3f38b3c4e767aafaace8e8432d9566c1b182c18a3c9b64513489009d2c5c0a`,
same Replay. JSON `0d01941ba08e4ac6d84fa638bd6951ff4f86293c3b0c1fdb501529440ea9c2a3`.
FF000804 G17 → G19 → G20; FF000807 G18 uninterrupted. WineDbg saw
179 static nodes on the rejected clone at 202 and the installed clone at
271, then 177 on restoration at 501. Source released at 510. At 341
38048 received `idleChairSitting` (#132); one probe receipt on A at 374
after HitFrame. All six Attack2 controls stayed on binding 1 for 80
steps each; no echo of #132. Live and offline checks passed.

### Referenced attack probe (AE 1.7.104)

Replay `7f6f60cb2f4e38ebcbef804f51bf37ad580307c6d402211994cfeb0de536bc03`.
`--graph-smoke reference` (cold, DLL `fb3f38b3…`), JSON
`2b51bbb0a3d220893067f8bc2ee079bad67be66727f7330e121b42c18140fb7f`.
`HLE_ProbeRef` points to `Behaviors\HLEProbe.hkx`, rooted at
`HLE_ProbeMG`. Swap names and flags 0/46 on the child and remap the
modifier's output only. `HitFrame` remains #25. FF00080B G17 activated
the child; FF000810 G18 used the root clip. Distinct templates, same
binding 1, one probe receipt on A at +34. The original character slots
and animation caches were used.

`--graph-smoke reference-private` mode 17, DLL
`7ff57f73c82c0f6f950a6785d58701db78f2774d34202a2bfcaab4931510c28e`,
JSON `5eb7a283de21f4df5d8fd34cf89fc91514bf722896f4ebb44531ae48ee1942b0`.
Private root `902b1ed5…`, child `c72fc174…`. FF000803 G17 → G19
→ G20, FF000805 uninterrupted G18. First verifier assumed one 63948
lookup. WineDbg found a second call returning to `+be5c20`; raw
`+be5c1b e8 f0 fe ff ff` calls 63948 recursively. Five resources,
separate child event and variable maps, 182 linked static nodes.
Discard at 202, both sources released at 214. Install at 272,
58328 activated the child at 341. Root machines saw #46 at 374
from the child's authored #0, followed by one receipt. 58331 deactivated
the child at 432. Restore at 501, both sources and their maps released
at 508. Offline replay checks the two lookups, activation window,
teardown and all 480 control samples. The ordinary stage captures
predate event flag columns; require those columns for the new fixtures.

### In-process Behavior tool (AE 1.7.104)

`Editor.lib` SHA-256 `e7b4b6d70e86694c7f3784a1f9a72f2eb2529c565c052780c7eea0a39e26c84c`.
The 16-stage Windows archive test passed under Wine. Three HorseProject
edits started at the archived graph: alias, nested state with a new hit
event, and reference. The latter reopened as two graphs, then restored
to zero loose files. A bad input name and a newly occupied child path
were refused before replacing the entry point. NativeAOT still reports
trim and dynamic-code warnings from dependencies; the tested paths use
the preserved HKX2 types. Replay and the DLL share `GraphIndex.Walk`.

Release link `78bb3edd…`. In-game test on WineDbg used a separate DLL
`0d079cfb1c319b56dafdd1f4d8c2740bebe58ac54acd6737fd643a18cdb534d3`
with local input, peer replay and screenshot instrumentation. No
`hle-session.bin`. F10 → F6 → Behavior opened on FF000802 G16. At
draw 119 only A took the private Attack1 choice, confirmed on slot 0
at 0.517 s. **Save shared behavior** created HorseBehavior
`fdbe541b087994ebc73c42285666748308b83369b7141e20efa102a82d6d45f6`
and HLEProbe `2e3fb3419635a56dbaab74b8717671f23e13f98bc2639aa65c18408ec4b93e42`.
Cold restart in a fresh sandbox with those two loose files: FF000807
and FF000817 both received #141 at 119 (the input fixture repeated
at 120), then HitFrame #25 and `HLE_Attack2_Hit` #142 at 152. Four
machine observations per tag per actor. A entered nested 2, slot 1.
This tests the new output name rather than the earlier #46 probe.
F6 restore removed both files together. F10 returned 252 samples.

The first **Try branch once** test (`d4be99fd…`, archive library
`f1cb18ee…`) installed the referenced branch at draw 126 on FF000806
and played state 2, Attack2 slot 1. The files were gone after playback,
but the verifier only read the latest 82 of 276 signals and missed
the restore. The UI also lost selection after cleanup overtook the
first restored sample. Follow the selected form across retirement and
check the entire signal history. The archive test now rejects a loose
animation introduced after indexing and verifies three temporary
layouts and their cleanup (`446b074f…`).

Repeat with input fixture `4c2a0671…`: FF000808 kept the selection
through three install → attack → restore cycles in one process. Referenced
state 2: install 130, HitFrame + marker 163, restore 222. Inline state 2:
326, 360, 419. Transition only: 529, 562 (no marker), 622. Each input
was #132, the test verified the restore signals and removal of the
temporary files after every run. Do not equate root dispatch with actor
receipt. The next build checks both, plus the active clip's source file.

Receipt repeat: `Editor.lib` `446b074f…`, Release link `a5b5aa30…`,
input fixture `fe1b3db60cf04db38b1197279e2bdc8008b7dea9799cca4f34d07dd69986603d`.
FF000808, peer FF000809. Evidence masks were 31, 31 and 23: entry 1,
correct nested state plus active Attack2 source and binding 2, HitFrame
receipt 4, test marker receipt 8 on the two modified branches only,
return 16. No repeated hit or marker (32). Screenshots show the active
referenced branch on G18 and stock restored on G19. All three previews
cleaned up their temporary files and F10 reopened the browser.

### Returning to an earlier stock save (AE 1.7.104)

`--graph-smoke cross-save`, mapped mode 18, DLL
`835079dc9d80d82f6b8e759a8fbccfafefe0b0340773b88bb2f6d785ef0a93a7`,
JSON `d610d58d5e019cde844de203378e9ead60e10d4220a41df87a159b2597fc72d6`.
WineDbg stopped at 35727 twice: stock at draw 180, private at 316.
At 481, 35728 received the first name, without the `Private` suffix.
FF000808 kept manager 50 and private graph 48 across the load. The first
post-load replay used Attack2 slots 0/1; a quiet rebuild gave A manager
53, graph 55, and both actors played slot 1. FF00081B kept manager 18
and graph 21. Verified live and offline. This pair shared the same
references across two saves. Never restore on the basis of FormID alone.

The in-process recovery build (`Editor.lib` `8ccda6d7…`, Release
`0e46269b…`) retains the staged files until the active task has finished
and checks the exact private clone with the manager update lock held.
The deactivation callback also clears the identity while admission is
closed. The 16-stage archive test, 115 research tests and ledger checks
(433 IDs, 72 RTTI tables, 95 dispatch slots) passed before the braking
experiment.

Recovery fixture `6cb44461dfd488193d675cf404c28022cbf57fc221d1e5a094c979413cb21e2b`
on FF000803 (peer FF000808). Interrupted the referenced preview during
playback four times. First, 35728 at `+622f30` loaded the earlier
stock save. SKSE messages 2/3 crossed epochs 1/2, then the private
identity cleared with a verified stock attachment (`restored`, 3).
Reopened Behavior with 214 samples. F6 returned to the picker, End
closed the tool and F10 reopened the actor list (388 samples). These
three requests each arrived while the clone was still active and all
finished with a verified restore. No temporary horse HKX remained.

Actor unload fixture `f734109a…`, Release link `01ea83f4…`: disabled
FF000806 mid-branch in QASmoke. The deactivation invalidated the
identity, reported retirement (`lost`, 6) and released the lease.
Re-enabled the actor; both FF000806 and FF000808 reappeared. Reopened
Behavior from F10. A new referenced run restored normally (3) and
verified all five playback checks (31). Disable/enable was local test
input, never a recovery operation.

### Triggered direction reads (AE 1.7.104)

`--graph-smoke brake`, mode 19, DLL `a12737768260c51818bdcded159bfd77bee430d5d342d4bfc2f66a9b1f2daecd`.
First run, `brake-01/graph-brake.json` `2789336c…`: both path calls
started at (−1683.268,1311.107), target offset (175,550). Repositioned
B before its request. FF000809 private G21 step 348 (draw 619) and
FF00080D stock G18 step 670 (draw 672) entered .5-turn braking at
115.36 and 117.55 u/s respectively. The queued reads ran at 619 and
673 before the next update in both cases. Channel 207557, the actor
REAL getter and graph word 45 all held `0x3f000000`. The independent
probe checks passed. The full course failed its diagonal-travel gate:
B advanced only about 47 units on X. Retain the failed capture.
Same-build repeat (`brake-02/`) again caught both .5 channels, this
time at draws 620/676. B advanced 47.57 units on X. Increase the target
X offset to 230 for `brake` only, keeping the >50 requirement.
At 230 (`brake-03/`, `8e195218…`), B passed 50 and read .5 at 682,
but A finished entirely forward. Next request: (205,550).
At 205 (`brake-04/`, `30000cc3…`), only B braked at .5, read at
670. The two targets share the requested XY but may move independently.
Next request: (190,550).
At 190 (`brake-05/`, `dea5261a…`), only B braked at .5 and it moved
40 units on X. A's first moving samples were displaced about −25,+15
from the path call in all five tests. B alone had been repositioned.
Next: apply the same placement to both at (−1710,1327) before the
original (+175,+550) request.

**Passed**, Debug `ea13a49bb7a77f34b647a10bf8fb226a6de1f802b4a243020bc7430437fb3ca6`,
JSON `8f3803f2db2520eb1fbf42b119f3afc911c053f4a2173b7b77d8c415165a66cd`.
WineDbg 37893 confirmed (−1710,1327) → (−1535,1877) at 321 and 476.
Different chickens and avoidance paths, not identical trajectories.
FF00080A private G21 travelled 522.61 units (ΔX 77.94); FF000816
stock G18 travelled 316.48 (ΔX 61.63). At 599 and 656 respectively
the first non-forward sample was .5 while speed fell. Channel 207557
and holder agreed before the next update. Of 15/13 non-forward samples
14/13 reached the next forward blend. 14 audits, 448 blend checks,
entry and idle receipts at 341/614 and 494/671. Restore at 946.

**Lease cancellation**, stock archive check `dfbcb112…`: 18 stages
including close before admission and close with the lease held.
The worker and renderer now claim state 6 by compare/exchange. Closing
cannot remove a staged file after admission. The worker publishes each
complete file with a no-replace rename and checks slots again before
offering the lease.

### Closing during mount (AE 1.7.104)

Local input DLL `af11d2e94b0d32c98ef8e243aea8b957b06bf0eeb13f57bf02a822e850b51429`.
The fixture delayed the first restore attempt to age 112 and requested
`ActivateRef` on FF000806 after the referenced action. The player mounted.
With mask 23 (paired generator, synchronization flag, mounted, busy),
F10 requested the browser. At mounted idle the mask was 4. A second
`ActivateRef` started dismount (23). All three observations had the same
clone, mailbox 7 and four staged files. At check 300 the mask was zero,
the restore succeeded (3), the clone token cleared, the four files were
gone and the browser returned with 256 samples. This interrupted the
editor, not the synchronized action. The release DLL does not activate
the horse or artificially delay the restoration. 117 research tests and
the strengthened first-blend and origin controls passed.

### Calibration and pose exchange (AE 1.7.104)

DogProject, state 30, heading 0, point 4, Y 55.48225, X 71.5 → 71.2.
`stride_course.py --single DogProject --pair 30 4 --saved` and again
with `--repeat` replay the recorded stock/preview pairs after a shared
write to disposable Data without a SpeedData overlay. The MOVT pace
control stays on. Both verified readback and rollback. The first attempt
without a fixed step found no comparable window. Fixed step results,
WalkForward slot 63, 1.2 s:

| Cold trial | World u/s | Clock | Stock drift at 12/18/24% | Saved drift | Saved minus predicted (18%) |
|---|---:|---:|---|---|---:|
| `69c14279…` | 55.4573 | .71546 | 9.199 / 10.702 / 10.831 | 8.291 / 10.072 / 10.263 | −.063 |
| `5c2f1dca…` | 55.4578 | .71546 | 9.175 / 10.535 / 10.757 | 8.232 / 10.096 / 10.264 | −.039 |

Error reports `7f2ae6b3…` and `e7569013…`; repeat Debug `8dc62ac8…`.
Offline model 10.774 → 10.135 u/s. The in-game fitter uses actual limb
velocities. Trim 2% at each end of the height distribution: one late
IK outlier otherwise moved the floor. `test_calibration.cpp` on both
371/475-update windows from `calibration.py` and `--repeat` proposed
71.2. Wrong duration, clock, graph, binding, update, teleport and flat
foot controls rejected. Compare the wrap step against binding duration.

The first UI test dereferenced an inactive project pointer. Use the
picker's project during activation. Fixture `0554ac1b…`, FF000803:
302 updates, 55.166 u/s, .74253x, 10.650 → predicted 10.095. The
explicit save matched the cold file byte for byte
(`7830faa0321344aad09e7b1708c472aca81698cf390734274f2c070f32d7eb0d`).
Cold fixture `a49427e7…`, FF000806: 305 updates, 55.163 u/s, .71070x,
10.314 u/s, residual +.219. No further consistent improvement.
These are estimated low-foot velocities, not physical collision tests.

HorseProject Attack2: Blender 5.2.5 imported 53 animated empties, frames
0–40. Unedited return max position error .0000194 and quaternion
`1−|dot|` error .00000024. Changing Horse_COM Z by 7 affected 41 samples.
LeanMeshIO's reflective `Marshal.SizeOf` initially failed in NativeAOT;
root the primitive descriptors. The first held test key imported three
times. Single press fixture `e72d176f…`, FF000807 and FF000816, draw
406, .68333 s: sample Z 110.805/103.805, scene Z 110.554/103.554.
F8 restored identical samples. The test driver ran Blender separately;
the DLL exchanges files and never starts Blender. Final axis/unit checks
passed the edited Blender file and 20-stage archive test, including
truncation, stale HKX, import, save and rollback (`Editor.lib` `812c492d…`,
Release `607a0bc3…`).

Duration-aware UI fixture `8f3cb9c4…`: FF000812, 301 updates, 55.1662 u/s,
.742539x. A hand edit to 72 survived the fit request with preview off.
Undo restored 71.5, preview applied 71.2, undo restored 71.5 again.
Reapply and save reproduced `7830faa0…`. Cold FF000806: 306 updates,
55.1626 u/s, .710712x. Measured 10.3923 vs predicted 10.3382 u/s
(+.0541); the fitter recommended no further change.

Blender negative controls: detaching HorsePelvis, starting at frame 1
and exporting at unit scale .1 were rejected for parent, key count and
units respectively.

### Winning IDLE records and normal playback (AE 1.7.104)

**Static path.** `39281+1c2` calls 39256 with action index 40 hex and
no explicit IDLE. 37147 calls 24602 at RVA `+66f726`. With no sequence
in progress, 24602 finds the action root, builds a condition context via
29871 (subject +0, target +8) and calls 24570 at `+3b90ff`. RCX is
the root, RDX the context and R8 the exclusion list. The recursive
search evaluates `IDLE+20` at `+3b7907` via 29889 and descends at
`+3b79de`. 24602 can reject a returned candidate or resolve a sequence.
Record this candidate separately from graph dispatch. The set probe
observes 32652 → 32633; no lookup means unknown, not a miss. See
[set consumers](animation-sets.md) for the other preload paths.
24565 links into a shared tree, 24584 can create a child array. No safe
live unlink or cache invalidation protocol established: restart required.

**Winning files.** SKSE DataLoaded, QASmoke, WineDbg. Fixture `e3af58e7…`
returned 80 plugins but zero IDLE identities via the per-type array.
Reading 400507 under 400517 with `GetFile()` returned 4,152 non-dynamic,
non-deleted winners, including 94 entries resolving to HorseBehavior.
The first fixture attempted to automate an edit while on a read-only
record. Select the intended row first. Resolve each plugin's MAST table
before comparing IDs and source files. A compact winner can be inspected;
the writer requires full masters. Unsupported CTDAs and extra fields
make the record read-only. The model uses a fixed roll, no time or
exclusion simulation, no sequence or blocking evaluation.

**Gameplay.** No direct event or explicit idle request. In the first
stock capture (`04e333f9…`), FF000810 had no selection on draws 1512–14,
then `0DCD77 → 0F1C1E` and #123, state 1 → 7 at 1515. The root's
external parent `013002` is `ActionIdle` in Skyrim.esm. In a separate
four-launch experiment (`5a9b5ff0…`), export HorseIdlePawing with both
GetRandomPercent tests `< 0` as a disposable `HLE-TestBad.esp`
(`dd07cf73…`). Restart with that winner. FF000809: 451 observed searches,
zero pawing selections and zero active pawing samples. At fixed roll 50
both limits `< 100` predicted pawing. Ridden and absent-target variants
did not. Revert returned to no match. A self-parent was rejected.

Reapply and export `HLE-Idles.esp` (`e68d2dcc…`, 369 bytes; masters
Skyrim.esm and HLE-TestBad.esp). Cold FF000801 G16: draw 1320 selected
`000F1C1E`, target zero, dispatched `idlePawing` #123, changed
NonCombatIdleBehavior 1 → 7 and activated `Idle Pawing.hkx`, binding 13.
42 sampled updates through .700 s. Peer FF00080B entered state 7 on
draw 1321. On the following restart the disabled but visible ESP was
locked. The journal and patch survived.

**Final replay, fixture `3bb88579…`.** Capture the return of 29889 only
for the same context within the admitted selector. FF000803: 455/455
Pawing tests failed, zero selections (`3c72aae4…`). Revert, simulated
ridden actor, absent target and parent cycle checks passed. The corrected
ESP reproduced the original hash. After restart FF000801 G16: 1,313
passing Pawing tests but only one Pawing choice (`22ec8c0f…`). Conditions
alone do not override the engine's exclusions. At draw 1323:

| Observation | Result |
|---|---|
| Recursive condition lists | Root pass, HeadShake fail, Ridden fail, NotRidden pass, Pawing pass |
| Candidate | 000F1C1E, target 0, winning HLE-Idles.esp |
| 32633 lookup for `idlePawing` | `FFFFFFFF` (miss); resource readiness unknown |
| Graph | #123, 1 → 7, `Idle Pawing.hkx` slot 13, 40 active samples through .667 s |

[In-game capture](../screenshots/creature-guide/idle-pawing.png).
Peer FF00080A changed state on 1322. The negative and positive logs
identify the same root and actor-specific selection route. They do not
establish a general AI simulation or a safe runtime relink.

With the ESP inactive but still present, the Skyrim process had an open
descriptor. Restore reported the lock without changing bytes (`7a83235b…`).
After hiding the file and restarting, F6 restored the journal (`d5428d91…`).
Reopening with only the failing winner reproduced the negative case;
export and immediate F6 restore removed the patch (`88d4fcb1…`).
NativeAOT `991aba0a…`, Release `91dc1ca1…`, 24 archive stages including
reordering, target-present control, stale source, readback and loaded
restore refusal. 118 research tests; 444 IDs, 72 RTTI tables, 95 slots.
Next independent check: native Windows, including mod-manager output
visibility on restart and two different saves.

### Deferred calibration experiments

Test a longer straight path, isolate the 0/0.05 heading boundary under
live edit, and validate mixed-clip pose prediction before allowing fits
between different gaits. Check the sampler-free comparison path on Flame Atronach.

Repeat the outlier trials in suitable spaces, especially dragon flight,
and isolate steady gaits. Check the actual active blend and generated pose
before extrapolating the human drift estimator. Observe save/load
invalidation before persisting handles or tokens.
