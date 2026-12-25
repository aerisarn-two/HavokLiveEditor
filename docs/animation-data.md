# AnimationData inspector

[Movement](../screenshots/2026-12-24-animation-horse.png) ·
[Bear trajectory](../screenshots/2026-12-24-travel-bear.png) ·
[Horse trajectory](../screenshots/2026-12-24-travel-horse.png) ·
[Annotation](../screenshots/2026-12-24-event-annotation.png) ·
[Behavior trigger](../screenshots/2026-12-24-event-trigger.png) ·
[Runtime evidence](../research/README.md#synchronized-event-saves) ·
[Attack sets and melee prediction](animation-sets.md)

From `~/Dev/skyrim`, after [building](locomotion-inspector.md#select-an-actor-and-tune-movement):

```bash
python3 HavokLiveEditor/research/actors.py --project HorseProject --edit-animationdata
```

Select one of the two creatures, then a clip. **Use live** selects the sampled
clip once. A layered graph can have other clips active at the same time.
**Backspace** closes the panel, **End** exits the time-limited game. The
interactive editor writes directly to installed `Data/meshes/animationdatasinglefile.txt`
and, for event sources, `Data/meshes/actors/.../*.hkx`.
To exercise the editor using disposable Data instead:

```bash
python3 HavokLiveEditor/research/actors.py --animation-smoke --screenshot
python3 HavokLiveEditor/research/actors.py --event-smoke --screenshot
python3 HavokLiveEditor/research/actors.py --travel-smoke --screenshot
```

## What the controls change

| Field | Save scope | Live behavior |
|---|---|---|
| Travel scale | Every XYZ key in the selected movement block | **Preview actor** scales translation only for the selected actor and clip when Skyrim's animation-driven movement agent reads matching keys. |
| Translation X/Y/Z | One component of one movement key | Cache only |
| Rotation yaw delta | One rotation key, degrees around Z | Cache only |
| Motion duration | Duration and times of translation and rotation keys | Cache only; does not stretch the animation or retime events |
| Cached playback | Selected clip | Cache only; the graph controls playback |
| Event time | By default the owning HKX and corresponding cache entries | Restart to load the saved time |

Hover the key line for all users of the movement block. Gray and mint lines
show original and staged forward displacement over local time. Amber markers
are cached events. Drag a marker or use **Event time** and the arrows to
select an occurrence, including events with identical times. **Undo** resets
the draft. Picking another clip, field, key or creature starts a new draft.

On HorseProject, **Replay attack** sends `attackStart_Attack1` or
`attackStart_Attack2` to the selected test subject. A graph may reject the
event. Check the last agent read, binding and observed event, not just the
checkbox. Preview is clip-local even when saving the block affects other clips.

## Comparing predicted and measured travel

Open `--project BearProject --edit-animationdata`, select `AttackLeft1`, set
**Travel scale** to 0.75, enable **Preview actor** and click **Replay attack**.
Choose `AttackLeft1[Mirrored]` on the second bear for the opposite attack.
These clips share movement key 4. Saving affects both; a preview applies to
one actor and clip. The `--travel-smoke` command runs this comparison in
disposable Data and repeats it in a fresh process with preview off.

**Last travel** shows the last uninterrupted sequence of movement reads for
the selected actor and clip. The left plot looks down on the path, with the
actor's initial forward direction up. The right plot shows distance from the
starting point over time. Hover it to read both XY coordinates at a step.

- **Predicted** (mint) integrates the AnimationData movement agent's returned
  displacement using the actor's observed heading at each step. This includes
  rotation and mirroring. During a blend it includes the other contributing
  clips. The scale label is the preview applied to the selected clip.
- **World** (amber) uses the actor's actual XY positions. **Gap** is the
  separation of the two endpoints, including sideways drift. All three are
  in game units. Distance from start can decrease when an attack recoils.
- A new clip cycle, interrupted reads or a preview scale change starts a new
  trace. A pending slider edit does not redraw past observations. A graph may
  play a clip without calling the animation-driven agent; in that case use
  the Actors list for world speed.

## Event sources

The cache and the graph can contain the same event. **Behavior**
shows triggers on the loaded node template, **Clone** shows the active clip
generator's trigger list, and **HKX track** shows annotations on its bound
animation. Times are raw seconds; a relative trigger is an offset from the
end. Event IDs are local to the owning behavior. A clone can include triggers
created from annotations. Multiple entries do not imply multiple dispatches.

**Last received** is a matching actor event associated with the latest
observed update of that clip. Other active layers can generate the same tag.
It is a frame-level observation, not proof of which node sent it.

### Saving an event

Select **Event time** and the occurrence. The source line shows the time
resolved from disk and the destination HKX. Enter an absolute clip time in
seconds. For a trigger relative to the end, the writer computes the signed
offset using the HKX playing length. For example, on HorseProject → Attack2,
`HitFrame` is in `animations/attack2.hkx`, while `returnToDefault` is in
`behaviors/horsebehavior.hkx`.

| Action | What changes |
|---|---|
| **Save synchronized** (default) | The HKX time and the matching `name:time` entries in AnimationData. |
| **Save HKX only** | Only the source time. This can leave the cache out of sync. |
| **Save cache time only** | Only the selected cache occurrence. On Attack2 this did not move the received HitFrame. |

If **Cache differs from HKX** appears, saving synchronized at the displayed
cached value applies that time to the source. **Undo** resets the draft to
the cache time. The loaded graph keeps its old values until restart.

Check the listed owners before saving a shared annotation. All of them use
the same HKX time. Synchronized save updates all compatible entries in the
project together. For example, the first FootFront in `walkforward.hkx`
belongs to six HorseProject clips. Ambiguous repeats, incompatible owners,
cross-project sources and unresolved paths disable HKX edits. The editor
never falls back to a cache-only save automatically.

## Persistence

The first save uses physical loose files where present and otherwise starts
from the stock Animations BSA. It writes loose files without modifying the
archive. Cache changes require a byte-exact HKSK round trip. HKX changes
replace just the identified time words and are parsed again before publication.
Split caches, stale snapshots and invalid edits are rejected. No virtual
profile or third-party BSA resolver.
One successful save per launch; reopen to load that revision. Use the
printed journal to restore previous files or remove first loose copies. Use
`event.json` for a source or synchronized save, `1.json` for cache only.
Undo successive saves in reverse order.

```bash
python3 HavokLiveEditor/research/animation_write.py --rollback /path/to/event.json
```
