# Havok Live Editor

Inspect Skyrim's live animation graphs and try different walk and run limits on one actor.
The SKSE plugin shows the speed the controller requested, the limits it received and how
fast the actor actually moved. You can compare two actors and undo a preview in game.

**Supported runtime: Skyrim Special Edition 1.7.104.0, Steam, Windows x64 only.**
Check `SkyrimSE.exe` → **Properties → Details**. The DLL rejects other versions,
including 1.6.1170 and VR.

[Download plugin](https://github.com/aerisarn-two/HavokLiveEditor/releases/latest/download/HavokLiveEditor-win64.zip) ·
[English PDF](https://github.com/aerisarn-two/HavokLiveEditor/releases/latest/download/HavokLiveEditor-Manual-EN.pdf) ·
[English manual](docs/manual.md) · [Manuale italiano](docs/manuale.md) ·
[Creature gallery](screenshots/2026-12-24-actor-controls/README.md)

## Install with SKSE

1. Install [SKSE64 2.3.1](https://skse.silverlock.org/), [Address Library for SKSE Plugins](https://www.nexusmods.com/skyrimspecialedition/mods/32444)
   (v13, with the database for 1.7.104.0) and the [Visual C++ x64 Redistributable](https://aka.ms/vs/17/release/vc_redist.x64.exe).
2. Open the [latest release](https://github.com/aerisarn-two/HavokLiveEditor/releases/latest)
   and download **HavokLiveEditor-win64.zip** under **Assets**.
   The English manual is a separate PDF. GitHub's source ZIP contains no DLL.
3. **MO2 or Vortex:** install the plugin ZIP as a mod and enable it. In Vortex, deploy your mods.
   **Manual installation:** extract the ZIP into the game's `Data` directory. The archive starts at `SKSE/`.
   Check these paths in your mod manager's data view or on disk:

   ```text
   Skyrim Special Edition/
   ├── SkyrimSE.exe
   ├── skse64_loader.exe
   └── Data/
       └── SKSE/
           └── Plugins/
               ├── HavokLiveEditor.dll
               └── versionlib-1-7-104-0.bin
   ```

4. Launch **SKSE** from your mod manager, or run `skse64_loader.exe` for a manual installation.
   Load a save. There is no ESP to enable or MCM to configure.

## Inspect an actor

Stand near the actor you want to inspect and close the menus. Choose a quiet spot:
**F10 starts one capture per game launch**. All active graphs share 8,192 samples,
so a busy inn uses them much faster than an empty room.

Press **F10**, use **↑ / ↓** to highlight a row and press **Enter**.
Look at **Ref** (the actor's reference ID) and **Project** (the animation project).
An unnamed actor can appear as `Unknown`. The player's two views share the same
reference, `00000014`, and the same movement limits.

![F10 actor list in the Bannered Mare, showing eight graphs and the two player views](screenshots/standalone/actors.png)

Press **P** to pin the selected actor, then select another row to compare them.
**World** is horizontal speed in game units per second, measured over about half a second.
`--` means a reading is unavailable, rather than zero.

## Try a 5% reduction and undo it

1. Open a row and wait for **Stock read** in **MOVT**, the movement-type panel.
   Keep **All** directions and **Both** gaits selected.
2. Press **PgDn** once. **Scale %** should show `95.0/95.0` for walk/run.
   This stages the change. Press **F8** to preview it on this actor.
3. Wait for **Preview read**. Compare **Actor** (the actor's original limits)
   with **Returned** (what the controller received). **MOVT** is the base record.
   A lower limit may leave **World XY** unchanged, for example during an animation-driven attack.

![MOVT preview at 95 percent with the controller's returned walk and run limits](screenshots/standalone/movt.png)

In the **Forward** row above, the walk/run limits dropped from `82.5/352.8` to
`78.4/335.1`. The player is standing still, so **World XY** is zero.

Press **F8** again and check for **Stock read**. **Returned** now matches **Actor**.
The draft still shows 95% so you can repeat the comparison. **Home** resets it to 100%.

![After undo, the stock limits are back while the 95 percent draft is retained](screenshots/standalone/undo.png)

## Controls

| Key | Action |
|---|---|
| **← / →** | Cycle Left, Right, Forward, Back and All. |
| **G** | Cycle Walk, Run and Both. |
| **PgUp / PgDn** | Adjust the selected values by 5 percentage points. Hold **Shift** for 0.1. |
| **F8** | Toggle between the staged limits and stock values. |
| **P** | Pin, replace or unpin the comparison actor. |
| **Backspace** | Close the details and cancel the preview. |
| **End** | Stop the capture and clear the preview. Skyrim keeps running. |

Switching actors cancels the preview. Loading another save, starting a new game or
filling the buffer ends an active capture. Restart Skyrim to capture again.
Changes are temporary: the plugin does not write MOVT records, HKX files or animation caches.

## Troubleshooting

- **F10 does nothing:** focus the game window, check for a conflicting hotkey and verify
  the two files above. Run `getskseversion` in the console to confirm SKSE is active.
  Check `Documents\My Games\Skyrim Special Edition\SKSE\skse64.log` for plugin load errors.
  If you already finished a capture, restart the game.
- **Waiting for a named controller read / Pending read:** let the actor move or select
  another actor. Only a fresh controller read can confirm the preview.
- **A pair stays at stock:** a walk limit higher than its run limit is rejected.
  Press **Home** and try scaling both together.

## Laboratory and development

The [English manual](docs/manual.md) starts with the SKSE workflow. Its numbered
chapters cover the separate [Linux/Wine laboratory](research/README.md#gameplay-probes):
SpeedData curves, behavior transitions, animation events, AI attack data and HKX reloads.
Those panels rely on the research launcher and its session files. The workspace scripts
also use sibling projects such as HKSK. They are unnecessary for the F10 inspector.

Pushing a tag runs the [Windows and PDF builds](.github/workflows/build.yml) and publishes
a GitHub Release with both files when both jobs succeed. Manual runs and workflow changes
on `main` produce Actions artifacts only. To build just the DLL using a configured
CommonLibSSE-NG installation, run these in an x64 Visual Studio developer shell:

```powershell
cmake -S native -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build --target HavokLiveEditor
cmake --install build --prefix dist --component plugin
```

For the PDF, install Python 3.12, Pango and DejaVu fonts, then run
`python -m pip install -r docs/requirements.txt` and `python docs/build_manual.py`.
The output is `dist/HavokLiveEditor-Manual-EN.pdf`.
