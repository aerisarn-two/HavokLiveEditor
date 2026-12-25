# AnimationSetData inspector and MovingAttack editor

[Horse combat](../screenshots/2026-12-24-sets-horse.png) ·
[Separate preload and attack sets](../screenshots/2026-12-24-sets-paired.png) ·
[Binding absent from set](../screenshots/2026-12-24-sets-omit.png) ·
[Dwarven sphere](../screenshots/2026-12-24-sets-sphere.png) ·
[Runtime evidence](../research/README.md#creature-set-inspector)

From `~/Dev/skyrim`, after [building](locomotion-inspector.md#select-an-actor-and-tune-movement):

```bash
python3 HavokLiveEditor/research/actors.py --project HorseProject --inspect-sets
python3 HavokLiveEditor/research/actors.py --project SphereCenturion --inspect-sets --combat
```

Run one command at a time. The first opens a pair of project actors in
QASmoke. The second pairs the first actor with a deer and requests combat.
The AI chooses whether and how to attack. The combat trial sets Confidence
and Aggression on the disposable attacker only. **End** exits early;
**Backspace** closes the panel, **Up/Down** and **Enter** inspect another
actor. Captures are time-limited.

`--inspect-sets` is read-only. It takes snapshots of the installed merged
caches (loose files first, otherwise `Skyrim - Animations.bsa`) and stages
them for the disposable game. It uses the stock game profile. Separate
per-project cache files are rejected because their precedence is unverified.

## Preview and save MovingAttack

[Pending AI check](../screenshots/2026-12-24-sets-pending.png) ·
[AI confirmed](../screenshots/2026-12-24-sets-confirmed.png) ·
[Combat and reload results](../research/README.md#movingattack-editor)

```bash
python3 HavokLiveEditor/research/actors.py --project HorseProject --edit-sets
```

This opens combat automatically. Select an attack in the **race owner**
set. The editor requires the observed hand pair, one unambiguous event,
a resolved first clip with a positive HitFrame and a matching type-0 melee
candidate. An idle actor, a preload-only set or a bash alone won't qualify.

1. **Preview attacker speed** turns the flag on. **Preview hit translation**
   turns it off. This only changes the selected actor's attack prediction
   for that hand pair. The shared loaded flag stays visible for comparison.
2. Wait for the next AI check. **Undo preview** requests the original mode
   on the next check; preview again to redo. If combat ends before the AI
   checks again, a pending request may never take effect.
3. **Save shared SetData** becomes available after **AI confirmed**.
   Hover over the line below the buttons to check the destination. It writes
   one digit in `Data/meshes/animationsetdatasinglefile.txt`. If the file
   was archive-only, the first save creates a loose copy from the archive.
   The change applies to **all users of the mapping on restart**. One
   shared save per session. **End** without saving discards the preview.

To restore the previous revision, exit the game and pass the journal path
printed at save time:

```bash
python3 HavokLiveEditor/research/set_inspector.py --rollback build/havok-live/set-history/<session>/sets/1.json
```

Replace `<session>` with the actual directory name. Rollback checks the
current file before restoring the backup or removing a first loose copy.
For an automated trial with temporary Data only, use
`python3 HavokLiveEditor/research/actors.py --set-edit-smoke --screenshot`.

## Which set does this actor use?

1. **Follow race owner** tracks the attack array for the last observed
   left/right hand types. Pick a set manually to inspect other mappings.
   `D` is the zero-based disk position, `L` the loaded index. Empty sets
   disappear on load, shifting later indices. A set can list attacks even
   when no race entry points to them.
2. **Preload** shows the last project queue and actor graph selections for
   the chosen event. The queue is project-wide. The graph can read extra
   variables; `unreadable` means a failed read, not zero. On a nonempty
   event miss with a single loaded set, the graph uses the global fallback
   (hover for the first file ID). This rule does not apply to the queue.
3. **File IDs** lists the selected set's resources in runtime order: name
   CRC, extension, folder CRC. Select an attack to watch the first clip.
   **Graph** compares its last observed binding ID with this list and shows
   the HKX annotation and actor receipt when observed. A match establishes
   membership, not how the file was loaded. The current live clip can differ.

## Reading the melee prediction

The file estimate samples the first clip's AnimationData translation at its
cached HitFrame at unit scale. **AI** shows the last observed candidate for
the selected actor and mapping. Impact time includes the context time
factor. Stationary travel reach is the scaled hit-vector length; moving
attacks use attacker speed times impact time. Neither is the total weapon
range. A candidate is not evidence that the AI sent the event.

**Refresh pending** means the AI has not evaluated this preview revision
or its candidate disagrees with the cache time or requested mode.
**Resampled** requires an observed
AI lookup of this mapping; **Reused** means the observed copy agrees without
a new lookup. Check the draw numbers: neither a disk change nor a matching
value proves a refresh. Graph event receipt uses clip-local time, independent
of AI prediction and damage timing.

The JSON capture under `build/havok-live/actors-<project>-sets.json` includes
the disk inventory, selector requests, equipped hand samples, prediction
history and sampled file IDs. Binding slots join `animation.frames[].seq`
and `tags[].seq`. Coverage and replay commands are in the evidence log.
