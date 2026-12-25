# AnimationSetData consumers — Steam 1.7.104.0

The same project has three different questions: **which files to prepare**,
**which attacks the race can predict**, and **which file the graph actually
plays**. They have different lookup keys and lifetimes. A positive answer
to one does not imply a positive answer to the others.

[Live experiment and builds](README.md#animationsetdata-consumers) ·
[AE IDs and RVAs](ae-1.7.104.tsv) · [Probe](set_probe.py) ·
[Stock index](Replay/SetProbe.cs) · [Inspector](../docs/animation-sets.md)

## What the executable reads

Static evidence: unpacked PE, `.pdata` function boundaries, direct references
in `objdump -d -Mintel`, MSVC RTTI slots and targeted Ghidra decompilation
with `CacheTargets.java`. Numbers below are AE IDs; offsets are hex. The
[older HKSK analysis](https://github.com/aerisarn-two/HKSK/blob/main/docs/animation-set-data-research.md) was
a source of leads. The live checks are called out separately.

There are 26 RIP-relative references to the manager cell 401554 in 15
functions. Its storage 402600 has one direct reference, in 32719. Five
functions manage lifetime (32624, 32625, 32645, 32719, 32720). The ten other
functions and their entry paths are below. The count is of direct references,
not of all possible users through pointers.

| Direct user | Where the key comes from | Destination |
|---|---|---|
| 43619, 43620 | Equip: 39432 → 39778/39779. Draw or Force Equip, proposed hand types | 32626 → 63968/63969 |
| 43621 | 39625 action event at +28; 39291 supplied event; 41694 movement event | 32627 → 63968 |
| 43622 | 39923 chosen idle, event at +50 | 32627 → 63969 |
| 43623, 43624 | Caller already has the graph manager. 39432 uses 43624 with the empty key | 32627 → 63968/63969 |
| 43628 | 38047, graph holder slot 3: base then Draw via 43627 | 32627 → 63970 |
| 43625 | QueuedActor/Character/Player slot 25, 13106: base then Draw for each project | 32628 → 63468 |
| 37923 | VampireLordEffect and WerewolfEffect slot 20, 34344/35091: destination race project, empty key | 32628 → 63468 |
| 25387 | TESRace slot 19, 25303: project and allowed equipment pairs | 32629 → race attack map |

No direct call, tail jump, RIP-relative address reference or absolute
function pointer found for 43623 or the 43626 wrapper of 43628. The
32630 variant also calls the graph walker but has no identified caller.
Do not count these as observed gameplay paths.

## Loading and choosing a set

32624 uses 32669 for both merged and split inputs. The V3 record in memory
has stride `0x88`: swap handles at +00, variable ranges at +18 (16-byte
records), grouped files at +30, attacks at +70 (24-byte records). The
parser inserts an empty handle if there are no swaps. It discards zero
resource IDs. A set **without any usable file IDs is removed**, including
its other fields. 32671 groups IDs by folder. 32660 expands them again
as 12-byte `{name, 0x786b68, folder}` IDs; disk order is folder/name/extension.
The loader also saves the first nonzero triple globally (402578/402580).

Stock HKSK census: 49 projects, 40 with one set, 9 with several. 990 disk
sets, **869 without attacks**; 737 attacks, 1,921 swap entries and 20,807
file triples. 77 empty sets leave 913 predicted runtime records. None of
the 77 contain attacks. DefaultMale and DefaultFemale each lose 12,
FirstPerson loses 52 and SphereCenturion loses `Sphere_Crossbow.txt`.
Never index the original set names with an unadjusted runtime ordinal.

Both selection routes use 32633. It returns the first matching **loaded**
index, or `UINT32_MAX`. The callers examined start at zero.

1. With an event, match an interned swap handle. An empty event with no
   supplied variables also takes this route, matching the empty handle.
2. With an empty event **and** supplied variables, skip swap matching but
   require at least one range on the set. This excludes unconditional sets.
3. Check all ranges, signed and inclusive. A supplied value takes priority;
   otherwise read the graph by name (63615). Without a graph, only in the
   variable-only branch and with a nonempty attack list, a missing variable
   can use its minimum (`0x1405441ea`–`0x140544204`). Otherwise it fails.
   The stock conditions also cover `iWantMountedWeaponAnims` and
   `bWantMountedWeaponAnims`, not just the two hands.

The caller matters even for the same key:

- **Queued load / transformation**: 32628 → 32665 looks up one named
  project without a graph. On a miss, append nothing. In 13106 the first
  selector is `0x174`: 43625 explicitly skips action resolution, using
  the empty key. A subsequent `0x43` Draw can append more to that list.
  For Draw/Force Equip and a live process, 43625 supplies actual equipped
  types (39195/39196 → 14220), but no mounted-animation variable.
  Transformation effects check the associated form type `0x0e` (race);
  37923 prepares model resources and animation IDs for the new race.
- **Graph request**: 32626 obtains the manager from holder slot 2;
  32627 already has it. 32634 locks at +A0, visits each graph in +40,
  and 32652 uses graph +1F0 to select by project. Success appends to a
  common list. A **nonempty key miss with exactly one loaded set** appends
  the global fallback instead (`0x140544b67`–`0x140544cb3`). This is one
  file, not the project's base set. A missing project or a miss with
  several sets does not append it.
- **Race attacks**: 32629 → 32665 uses the empty key with supplied hands.
  If selection fails and there is exactly one loaded set, it returns
  that set's attack array. No such fallback for a second loaded set.

## Actions, movement and the file manager

43645 prepares action data. 37147 uses an existing event or 24602 resolves
an idle and copies +50 to action data +28. Resolving the key does not
send the event. Default-object names were checked in the PE (Draw entry
`0x14207c588`, stride 24). Equip chooses Draw `0x43` or Force Equip `0x51`
when `(actor[+CC] & 0xe0) > 0x5f`; 39778/39779 supply the proposed pair,
so graph values need not have changed yet. 41694 is MovementControllerNPC
subobject +130 slot 1: Path Start/End, Large Movement Delta and Move Stop
(`0x53/54/55/62`) contribute resolved idle events to +58 in `0x68`-byte
records. The controller requests these files before use.

43613 publishes the file manager 401579 and clip-loader alias 407512,
subject to 43615's cached inverse of `bInitiallyLoadAllClips:Animation`
(382138, default 0). Publication can be later than cache construction.

- 63968 and 63969 create `0x68`-byte requests only for nonempty lists;
  63969 also requires a function pointer. These are **two callback forms**.
  63997 dispatches an object at +40 via slot 1, or a function at +48 with
  context +50. 40071 tail-calls 40055, which swaps the resources
  into a process slot indexed by request type. Other routes to 40055:
  `InstantInteractionCallback` (39689), `RunActionAnimationLoadedCallback`
  (39762), `WeaponAnimationLoadedCallback` (40110), all slot 1.
  63970 resolves on the
  calling path via 64002 (can wait) and notifies directly; 38047 uses
  `ProcessCallbackAdapter` → 38279 → 40055.
- A caller flag and count ≤ `uiMaxPermanentSetSize:Animation` (385995,
  default 5) gate request byte +61. Size alone is insufficient. 63980
  services the queue under `bShouldProcessRequests:Animation` (385992,
  default 1) and dispatches completions. 63971 → 63986 cancels active
  or queued work, or disables notification (+60) for a completed request.
- **Save/load**: 39429 saves process slots starting at 3; MovementControllerNPC
  slot 18 (41715) saves its +1A8/+188 request and held resources. Both
  call 43629, which uses `AnimationStreamSaveGame` and 63975/63976.
  64009 serializes +61, count and IDs of pending and resolved resources.
  39430 and MovementControllerNPC slot 19 (41716) use the load wrappers
  43630/43631. 63977/63978 → 64010 reads IDs from `AnimationStreamLoadGame`
  and reissues through 63968/63969 without selecting a set again. This
  explains a possible stale list after editing; actual invalidation on a
  restored save remains unmeasured.

## Independent clip loading

32893/32902 ask the holder at slot 6. TESObjectREFR returns true (20033),
Actor/Character/PlayerCharacter false (37981). 63585 → 63846 selects an
asset loader or `NullAssetLoader` for linking (63950 → 63947). On the
deferred path 63850 builds IDs from character animation strings, not the
set list. A character binding is a 32-byte entry at graph +200 → +40,
bounded by count +50 (63600).

Activation 59252 uses clip-loader slot 1, 63981. 63987 looks up the
binding (+70) and tests the file ID. Demand on a miss goes through 63989,
including a queue counting waiters. Clip +30 distinguishes pending (8)
from resolved (12) and failure (4); 12 can also mean an empty ID, so
observe the binding and event as well. Slots 2/3 (63982/63983) poll and
release. Seeing the clip-loader entry is **not** proof of a cache miss.

### Idle resource lifetime

[Two-horse trace and builds](README.md#horse-idle-hkx-reload) ·
[WineDbg driver](idle_probe.py) · [Pose override](../native/reload.cpp).
On 1.7.104, `HorseProject` binding **4** pointed at the same entry
`{4250954249, 7891816, 2682081315}` on both wrappers. At the return
address `ae7b96` in 59252 the loader had been called with the clip in R8.
Even across new activations after a same-path rename, the controls at
clip +88 led through control +38 → binding +18 to one shared spline.
None of the observed 63989 requests matched Idle. This does not identify
the initial preload or prove when the shared object is evicted.

59257 (226785 slot 17 hex) → 59278, return `ae8b7d`. Stop at `aeacd4`
for `call [r10+20]`, `aeacd8` for the resulting transforms. RSI = clip,
R15 = animation, EBX = requested transform count, RDI = output. At
the call these last three are RCX, R8D, R9; XMM1 takes clip +F0.
The partial-track request was 39, not the file's 53. Slot 4 on 233278
is 65539 (spline); on 233268 it is 65509 (interleaved). Track 1 Z is
the float at output +38 hex, corresponding to `Horse_COM`.

Trial 8 scopes the replacement to one matching Generate call and
thread. It keeps an immutable revision alive across the call and feeds
65509 a temporary interleaved view with the **original** time and partial
count. It neither swaps the shared binding nor retains the control.
Observe the generated track, the subsequently observed node and a
completed Present separately. Multiple Idle clones can generate in a
single draw with different clocks; successive rows need not describe
the same clone. On cold load with the hooks off, the loose interleaved
animation itself is shared.

### Creature binding and clock overrides (HLEI)

The character string table, not the movement key, supplies the binding
ordinal. Compare the three path CRC words with `wrapper+200 → +40`
at `32 * ordinal` bytes, then compare the control binding's skeleton,
maps and blend hint, the codec vtable, duration and both track counts.
`DeerProject / CLIP_Idle_Default` uses slot 8, `{1039225057,7891816,1268773260}`,
42 identity tracks, `Elk_COM` at track 1. Both deer requested 42.
On the current horse pair different Idle uses requested 39 **and** 53.
The pose hook preserves the caller's partial count, including float slots.

On the pinned PE 59253 (`226785[5]`) copies clone +F0 to control +10
at `ae82db`, advances at `ae8355` and writes the new local time at
`ae8373`. `ae83aa` calls 59274; the clone stores its result at +B0.
`ae841b` and `ae8485` then call the interval and acyclic trigger paths.
The selected clone borrows a private binding for this update only;
the shared table never points into the revision. On a duration change,
scale local time into edited seconds before update and back to the
loaded clock on return. Generate converts that phase to edited seconds
for sampling. An annotation edit borrows a copy of the active triggers
with matching absolute annotation times replaced. Restored trigger
and bound annotation observations therefore still show the base words.
Check the actor receipt separately, as in the [live trials](README.md#creature-hkx-reload).

59274 skips motion if flags bit `20` hex is set or animation +20 is
null. It calls slot `D` (64333 on both animation tables) at `aea4f3`
and scales translation by the character factor at `aea501`. Default
reference frame vtable 233315 slots 3/4 resolve to 65605/65606.
These are dispatch checks; a clip delta alone is not actor displacement.

## Attack prediction, not event dispatch

25387 can reuse a map by project. For a new map the race equipment mask
(+428) filters both hands. Types 5, 6, 7 and 12 pair with themselves;
the other nine pair only with other non-two-handed types. Thus **at most
85** queries (9 × 9 + 4), not 121. Nonempty results are stored by
`right << 16 | left` in the map at race +2D0/+2D8. The result points
at the loaded set's attack array. 38579/38580 derive and retrieve this
key for the actor. A sweep with `set_probe.select_set` across all 85 pairs,
before any race mask, finds four stock attack-bearing sets never selected
by this route: `_MTSolo.txt` for both third-person human projects,
`MTSolo.txt` for FirstPerson and `FullCharacter.txt` for SphereCenturion.
All lack ranges in multi-set projects. For the sphere, 0/0 instead selects
`Sphere_1HMCombat.txt`. The other sets can still supply files.

The two consumers of 49170 are **Attack** (213789 slot 2 → 49199 →
49178) and **Bash** (212595 slot 2 → 47861 → 47841). The corresponding
behavior-tree nodes create melee and block contexts via slot 2 of
213763 and 212569 (49198 and 47860). Both run 49167 then 49176, the
block path via the tail jump 49169. 49176 starts with the actor base
form's `BGSAttackDataMap` (actor +40 → +130), **not** the SetData list.
It filters the `BGSAttackData` flags at +28: bit 1 must agree with
context type 1 (bash), bit 3 with type 2 (charge). It creates 48-byte
candidates, then calls 49177. Adding an attack to SetData alone will not
add a candidate to this map.

49170 also calls 49177 before selecting (`0x1408b7eb6`). 49177
checks for a changed key (+0C), then a changed array pointer (+10)
before rebuilding predictions. These are nested tests: an in-place edit
does not pass either, and even a new key sharing the array skips sampling.
It matches the candidate event (`BGSAttackData` +10) and passes
the **first clip name** to 27400 (`0x1408b9410`). 32573 supplies the
AnimationData clip and motion; 32577 looks for the first cached HitFrame
(400294), 32578 samples translation there. The candidate stores scaled
hit and final translations at +08/+14, reach at +20 and time at +24.
The moving byte (`atoi > 0`) selects `-1` instead of the hit vector length.
49170 filters out nonpositive times and uses the context maximum (+30) in its
coarse range gate with `fCombatAttackCheckTargetRangeDistance` (512).
49171 uses `t = cached hit time × context[+34]`. 49167 initializes +34
to 1, then for non-bash attacks stores the reciprocal of a successful
holder slot 16 read (38052). The variables are `weaponSpeedMult` for
type 0 and `leftWeaponSpeedMult` otherwise (fixed strings 400281
+368/+370, call `0x1408b7bb1`). Bash uses `fCombatBashReach` (128).

49171 substitutes attacker speed (37957) × t for negative reach. It
adds base reach, a combat parameter and **target** speed × t for the
distance rejection. The next test transforms the **end** vector at +14
into world space for `0x140563180`. For predicted attacker position,
moving attacks use 47309; others use the **hit** vector at +08 above
`fCombatAttackStationaryAttackDistance` (5), with further travel checks
above `fCombatAttackMovingAttackDistance` (32). On success, 49170 passes
the candidate's event to `0x14080e1c0` and records the recovery timer.

There are two distinct save/load paths. The file requests above restore
IDs. For a saved **melee context**, 213763 slots 6/7 (49210/49207) write
and read base reach, time factor, type, timer, object and per-candidate
timers (+28). The restore initializes key = -1, array = null and calls
49176 **before** reading the candidate timers. Block restore (212569
slot 7 → 47873 → 49175) also rebuilds. Thus hit translation/time are
derived again on these paths, rather than serialized as part of the timer.

### Runtime confirmation

The [AI experiment](README.md#ai-melee-prediction) reached 49170 and
49171 with an actual EncHorseGrey attacking EncDeer. The **hit**, not
the end, determines stationary travel reach on this build. This matters
when consulting older HKSK comments: Attack2 ended at Y = 101.823 in
both tests, but sampling at .566667 vs .9 s gave 126.813 vs 113.582 at
+20. The actor received the annotation near .58 s even when the accepted
candidate used .9 s. This does not measure when damage was applied.

Changing only `MovingAttack` to 1 preserved both vectors and the time,
stored -1 at +20 and took the attacker-speed path in all five Attack2
checks. The value -1 selects a calculation; it is not a negative distance.

An in-place source edit did not change the active context. The same
context resampled only when both cached comparisons missed. A new
context read the edit directly. Time factors other than 1 and restoring
a saved context still need live confirmation.

### Inspector observations

The [native inspector](../native/sets.cpp) checks the direct call target
at each of these sites against the pinned ledger before installing any
SetData probes. Offsets and RVAs are hex:

| Caller + offset | Call RVA | Target | Observation |
|---|---|---|---|
| 32628 +29 | 543dd9 | 32665 | Project queue, event, supplied inputs, set address → ordinal |
| 32652 +158 | 544c08 | 32633 | Character graph, inputs, loaded ordinal or miss |
| 32633 +188 | 5441d8 | 63615 | Graph read result; record value only on success |
| 49176 +343 | 8b9173 | 49177 | Build: copy the resulting type-0 candidates |
| 49170 +156 | 8b7eb6 | 49177 | Pre-selection check: copy the same fields |
| 49177 +a9 | 8b92a9 | 38579 | Identify the actor in the current refresh |
| 49177 +bf | 8b92bf | 38580 | HLEF: resolve the race array before a scoped preview |
| 27400 +35 | 449f55 | 32573 | Identify each mapping whose first clip was sampled |

Graph reads and samples are correlated only inside the enclosing call
on the same thread. The observer separately calls 32573/32577 *after*
49177, outside the sampling site, to read the current source time. This
does not increment the AI sample count. A missing array produces an
unresolved source. The UI uses copied values and build counts, never
addresses of contexts or candidates. A build count is an observation
sequence, not a persistent context ID.

Every 30 draws a main-thread task resolves the course handles (two
normally, four during the edit smoke test) and
queries 38579/38580. The array must match a loaded set's +70 exactly.
This is a periodic observation, independent of the last AI decision.
The [sphere trial](README.md#creature-set-inspector) saw hands 7/7
without an owner and later 0/0 with owner 1. This was before the first
observed build; it does not demonstrate a natural resample inside a
running context.

The manifest describes disk swaps, ranges, attack lists and usable IDs.
Startup verifies loaded count, attack counts, event names, first clips and
moving bits. A watched clip's resource ID comes from the live graph binding
table and is published with the frame. The global fallback is inferred
from the graph selector result and live fallback table, using the rule
measured above. Only the separate 63989 probe establishes demand.

### MovingAttack preview lifetime

HLEF adds one checked call at `49177+bf` (direct call to RVA `6ca2f0`).
The actor-local preview operates on the **existing AI refresh path**.
It does not retain a context for later use or synthesize a combat check.
The [experiment](README.md#movingattack-editor) distinguishes a changed
candidate from a successful attack.

1. The render thread publishes a value copy: serial, actor, equipment
   key, disk set, attack ordinal, requested bit. Only a matching type-0
   observation is editable. `49176` and `49170` each call `49177` with
   the request and a private scratch buffer scoped to this call.
2. The equipped-key call identifies the actor. For the matching live
   array, find the candidate by event handle. If its reach sign differs
   from the requested mode, invalidate the cached key at +0C. Resolve
   the real race array normally. Clear +10 only on that confirmed
   mapping when forcing a refresh, so undo cannot accidentally satisfy
   the same-array comparison. A new context takes the original lookup.
3. If actor, hands and array match, copy the 24-byte array header and
   at most 64 24-byte attack records. Borrow their clip lists, changing
   only byte +10 of one private entry. The original loop samples the
   candidates, chooses -1 or the hit length and computes the maximum.
   The wrapper restores the real array address before returning to
   `49176`/`49170`. Undo uses the canonical array directly.
4. The UI checks serial, mapping, sampled clip, time and resulting
   reach sign before allowing a shared save. `ai` rows append the
   request serial and forced-key flag; a fresh build can apply an
   overlay without the forced-key flag. Disk save never changes the
   shared array of the running game.
