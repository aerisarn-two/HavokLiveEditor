# Havok Live Editor

Tune a creature’s gait, adjust when an attack lands, or replace an animation while Skyrim is running. Select a creature in the game and Havok Live Editor finds its project automatically.

[**Download v0.2.0 for Windows x64**](https://github.com/aerisarn-two/HavokLiveEditor/releases/download/v0.2.0/HavokLiveEditor-win64.zip) ·
[Illustrated English PDF](https://github.com/aerisarn-two/HavokLiveEditor/releases/download/v0.2.0/HavokLiveEditor-Manual-EN.pdf) ·
[English manual](docs/manual.md) · [Manuale italiano](docs/manuale.md)

**Requires Skyrim Special Edition 1.7.104.0 (Steam, Windows x64).** Check `SkyrimSE.exe` → **Properties → Details**. The plugin runs entirely inside Skyrim as a single SKSE DLL. No Python or separate .NET installation is needed.

**New in [v0.2.0](https://github.com/aerisarn-two/HavokLiveEditor/releases/tag/v0.2.0):** switch creatures and tools, close the editor and reopen it in the same game. Old measurements clear automatically while your active preview and draft stay open.

**Development build:** [Behavior](docs/graph-debugger.md) opens a live graph from the selected actor. Inspect state changes, events, bindings and variables. Stock HorseProject supports a one-shot transition preview and shared authoring of an additional Attack2 action.

The [paired live laboratory](docs/graph-debugger.md#live-creature-revisions) can load successive compatible behavior HKX files for one creature, replay an input on both actors and restore the original graph without restarting Skyrim. It can also adjust a clip clock from a measured HitFrame.

[Live HKX](docs/manual.md#edit-the-pose-in-blender) exchanges baked poses with Blender. In SpeedData, **Stride calibration** measures recent strides on stock dog, wolf and horse rigs and suggests a point only when all three contact estimates improve.

[IDLE](docs/manual.md#8c--change-which-idle-a-creature-chooses) follows Skyrim’s choices from condition checks to the active clip. Test a draft against simulated inputs, then export a separate `HLE-Idles.esp` and restart to load it.

## Install

1. Install [SKSE64 2.3.1](https://skse.silverlock.org/), [Address Library for SKSE Plugins v13](https://www.nexusmods.com/skyrimspecialedition/mods/32444) and the [Visual C++ x64 Redistributable](https://aka.ms/vs/17/release/vc_redist.x64.exe).
2. Install **HavokLiveEditor-win64.zip** in MO2 or Vortex. Enable the mod and deploy it if required. For a manual install, extract the ZIP into the game’s `Data` folder.
3. Check that `Data\SKSE\Plugins` contains `HavokLiveEditor.dll` and `versionlib-1-7-104-0.bin`. Launch **SKSE** from your mod manager or run `skse64_loader.exe`.

## Start with a creature

Load a save near a creature, close the menus and press **F10**. Select a row with **↑/↓**. If two creatures have the same name, use the **Ref** column to tell them apart.

![Actors list showing two horses with different reference IDs](screenshots/creature-guide/actors.png)

| Key | Action |
|---|---|
| **Enter** | Inspect the selected actor’s movement limits. **Backspace** closes the detail view. |
| **F6** | Open **Creature tools** for the selected actor, or switch tools. |
| **←/→** | Choose a tool. For **Live HKX**, use **PgUp/PgDn** to choose a clip. Press **Enter** to start. |
| **F10** | Return from a tool to all actors, or reopen the editor after closing it. |
| **End** | Close the editor and clear local previews. |

**Try a reversible change:** select a walking horse, press **Enter**, then **PgDn** once to set the movement limits to 95%. Press **F8** and wait for **Preview read**. Compare **Returned** (the limits Skyrim read) with **World XY** (actual speed). Press **F8** again to undo.

## Choose a tool

![Creature tools for the selected horse](screenshots/creature-guide/picker.png)

| Goal | Tool |
|---|---|
| Try different walk or run limits | **MOVT** under **Enter**. Preview only, for one actor. |
| Reduce foot sliding at a particular gait | **SpeedData**. Adjust a curve point for the current state and direction. |
| Shorten a lunge or move the moment of impact | **AnimationData**. Preview **Travel scale** or edit **HitFrame** with a synchronized save. |
| [Sync a sound effect to a gesture](docs/manual.md#5a--sync-sound-effects-to-animation) | **AnimationData → Event time**. Adjust the sound cue without moving **HitFrame**. |
| Change how the AI estimates attack range | **Attack sets**. Change **MovingAttack** and wait for **AI confirmed**. |
| Replace the pose or animation itself | **Live HKX**. Preview a compatible clip on one actor before saving. |

## Replace an animation while playing

1. Select a horse and choose **F6 → Live HKX → Attack2 → Start editing**. Press **F7** to request the attack. Skyrim samples the original as it plays.
2. When export finishes, open `%LOCALAPPDATA%\HavokLiveEditor\Work` in File Explorer. Find the filename shown under **Watcher** and keep a copy as a template.
3. Save a compatible **Skyrim SE interleaved (uncompressed) HKX** over the watched file. Keep the same skeleton, track order and binding. Leave the game running.
4. Replay the attack. **Revision** means the file passed validation. **Preview** means the selected horse used it. Toggle **F8** to compare with **Original**.

![Live HKX showing the original clip on one horse and the edited pose on another](screenshots/creature-guide/live.png)

At **0.667 seconds**, the edited horse’s center of mass is **7 units higher** than the control’s: 110.554 versus 103.554. After **F8** both horses returned to 103.554. See the [illustrated manual](docs/manual.md) for file requirements, timing edits and troubleshooting.

## Save and restore

**Previews are local. Saves affect every creature that uses the file.** Switching tools, closing the editor or loading a game clears unsaved drafts and previews. Loading an older game save does not undo a file edit.

In the horse example, **Save shared HKX** followed by a restart gave both horses the edited height of **110.554**. The panel now says **Original** because Skyrim loaded the saved animation as its starting point.

![Both horses using the saved animation after restart](screenshots/creature-guide/shared.png)

- **Save:** use a writable test profile. The editor writes loose files under `Data\meshes`. Check MO2’s **Overwrite** folder or your mod manager’s deployment destination. Restart Skyrim to verify files the game has already cached.
- **Restore:** keep the same profile and load order. Select an actor, then choose **F6 → Restore last save… → Restore files**. This restores the latest shared edit across all creatures, regardless of the selected actor. Restart Skyrim to load the restored files.
- **Backups:** keep `%LOCALAPPDATA%\HavokLiveEditor\History` if you remove the plugin.

The editor reads `Skyrim - Animations.bsa` and visible loose overrides. If another archive supplies the winning animation, make it available as a loose file before editing.

## Build and verification

The [Windows workflow](.github/workflows/build.yml) pins CommonLibSSE-NG and vcpkg, compiles the C# asset code to a Windows x64 NativeAOT static library, then links it with the native SKSE plugin. The [editor build notes](editor/README.md) cover local builds and the disposable archive check. [Runtime evidence](research/README.md) and [development plan](PLAN.md) cover ongoing work.

Tags publish the plugin ZIP and English PDF together. For a local PDF use Node 24, Chrome and DejaVu Sans, run `npm ci --prefix docs` and `node docs/build_manual.mjs` with `CHROME_PATH` pointing to Chrome. Output goes to `dist`.
