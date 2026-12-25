# Havok Live Editor

**Movement preview · 0.1.0**\
Skyrim Special Edition 1.7.104.0 · Steam · Windows x64

Use this release to inspect nearby actors and try different movement limits without changing the game’s files. The preview affects one actor. You can compare it with another actor, undo it and close the editor in game.

![A horse’s forward walking limit before and after the edit](../screenshots/creature-guide/horse.png)

### Install the plugin

1. Check `SkyrimSE.exe` → **Properties → Details**. You need **1.7.104.0**. This build cannot load on 1.6.1170 or VR.
2. Install [SKSE64 2.3.1](https://skse.silverlock.org/), [Address Library v13](https://www.nexusmods.com/skyrimspecialedition/mods/32444) for this game version and the [Visual C++ x64 Redistributable](https://aka.ms/vs/17/release/vc_redist.x64.exe).
3. Download **HavokLiveEditor-win64.zip** from [release 0.1.0](https://github.com/aerisarn-two/HavokLiveEditor/releases/tag/v0.1.0). Install and enable the archive in MO2 or Vortex. Deploy if required. For a manual installation, extract the ZIP into the game’s `Data` directory.
4. Verify that `Data\SKSE\Plugins` contains `HavokLiveEditor.dll` and `versionlib-1-7-104-0.bin`.
5. Launch **SKSE** from the mod manager, or run `skse64_loader.exe`. Load a save near the creature you want to inspect. Close the menus and press **F10**.

> **One capture per launch.** Prepare your scene first. The session ends after 8,192 graph updates, when you press **End**, or when you load another save. Restart Skyrim to capture again.

## 1 · Choose an actor

Select an actor with **↑/↓** and **Enter**, or click its row. Use the reference ID and project to distinguish similar-looking animals.

![The Actors panel lists live references and their graph projects](../screenshots/standalone/actors.png)

Press **P** to pin the current actor, then select another for comparison. Compare two creatures walking in the same direction on level ground. **Backspace** closes the detail view. Changing actors cancels the current preview.

### Read the movement panel

| Label | What to look for |
|---|---|
| MOVT | The movement type’s loaded walk and run limits |
| Actor | The limits resolved for this actor before your edit |
| Scale % | Requested percentages for walk and run |
| Returned | The last values the controller actually read |
| World XY | Horizontal speed in game units per second |

A new limit can appear under **Returned** while **World XY** stays at zero. The first is a ceiling; the second measures travel. A creature that is standing still, turning or being moved by an animation may not use that ceiling.

## 2 · Try a slower walk

Choose a horse with room to move. Note its current **Forward** values before changing anything.

1. Cycle direction with **←/→** until **Forward** is selected. Press **G** to select **Walk**. This keeps the horse’s running limit independent.
2. Press **PgDn** for 95%. Press **F8** to preview. Wait for **Preview read** and check **Returned**.
3. Compare the horse’s steps and **World XY** against the pinned actor. Press **F8** again to undo the preview. **Home** resets the draft.

![Forward walk reduced to 74.9 percent while running stays unchanged](../screenshots/creature-guide/horse.png)

The larger example above takes walking from **125.1 to 93.7** units per second while running stays at **450**. **PgUp/PgDn** changes five percentage points. Hold **Shift** to adjust by 0.1. Zero stays zero. A walk limit that would exceed the run limit is ignored.

### If something looks wrong

- **Pending read:** wait for the creature to move or try another actor. Only a fresh controller read confirms a change.
- **No panel:** check the SKSE installation with `getskseversion` in the console. Close the console before using F10. Check `Documents\My Games\Skyrim Special Edition\SKSE\skse64.log` for plugin load errors.
- **Capture ended:** restart Skyrim. Pressing **End** clears local previews. Version 0.1.0 does not save movement records or edit animations.
