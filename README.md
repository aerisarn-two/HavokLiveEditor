# Havok Live Editor

Tune creature movement, attack timing and animation in Skyrim. Pick a live actor, compare a preview with the original, then decide whether to save the change for everyone using the asset.

[Download the plugin](https://github.com/aerisarn-two/HavokLiveEditor/releases/latest/download/HavokLiveEditor-win64.zip) ·
[Illustrated English PDF](https://github.com/aerisarn-two/HavokLiveEditor/releases/latest/download/HavokLiveEditor-Manual-EN.pdf) ·
[English manual](docs/manual.md) · [Manuale italiano](docs/manuale.md)

**Skyrim Special Edition 1.7.104.0, Steam, Windows x64 only.** Check `SkyrimSE.exe` → **Properties → Details**. These instructions describe **0.2.0**. The earlier **0.1.0** release has only the F10 movement preview.

## Install

1. Install [SKSE64 2.3.1](https://skse.silverlock.org/), [Address Library for SKSE Plugins v13](https://www.nexusmods.com/skyrimspecialedition/mods/32444) and the [Visual C++ x64 Redistributable](https://aka.ms/vs/17/release/vc_redist.x64.exe).
2. Install **HavokLiveEditor-win64.zip** as a mod in MO2 or Vortex. Enable it and deploy if required. For a manual install, extract it into `Data`. The source archive has no DLL.
3. Check that `Data\SKSE\Plugins` contains `HavokLiveEditor.dll` and `versionlib-1-7-104-0.bin`. Start Skyrim through SKSE in the same profile.

The editor runs inside Skyrim as one SKSE DLL. No additional runtime, service or launcher is needed.

## Start with a creature

Press **F10** near the creature and select its row with **↑/↓**. Press **Enter** to inspect movement limits or **F6** for **Creature tools**. The editor identifies the project from the actor. Press **F6** to switch tools, **F10** to return to all actors or **End** to close. Reopen with **F10** whenever you like.

![Creature tools for the selected horse](screenshots/creature-guide/picker.png)

| What you want to change | Where to start |
|---|---|
| Walk or run limits for one actor | **F10** → select an actor → **Enter** → **PgDn** → **F8**. Press **F8** again to undo. |
| Foot sliding at a particular gait | **SpeedData** → match state and heading → adjust a curve point. |
| Lunge distance, cached playback or HitFrame | **AnimationData** → select the attack and field. |
| How melee AI predicts an attack | **Attack sets** → follow the race owner and confirm a live AI read. |
| Replace the playing animation | **Live HKX** → choose a clip → preview a compatible SE interleaved file. |

Use **↑/↓** and **Enter** to inspect an actor. **Backspace** closes the detail view. **End** stops capture. Read the [worked examples](docs/manual.md) before saving.

**Preview is temporary. Save writes shared loose files to `Data\meshes`.** Use a test profile with writable output and check which mod supplies the files. The editor reads `Skyrim - Animations.bsa` and visible loose overrides. It cannot determine priority among other archives. Keep the same profile and load order when restoring. Under **Creature tools → Restore last save… → Restore files**, restore the most recent shared save. Restart Skyrim to load the restored files.

## Build and verification

The [Windows workflow](.github/workflows/build.yml) pins CommonLibSSE-NG and vcpkg, compiles the C# asset code to a Windows x64 NativeAOT static library, then links it with the native SKSE plugin. The [editor build notes](editor/README.md) cover local builds and the disposable archive check. [Runtime evidence](research/README.md) and [development plan](PLAN.md) cover ongoing work.

Tags publish the plugin ZIP and English PDF together. For a local PDF use Node 24, Chrome and DejaVu Sans, run `npm ci --prefix docs` and `node docs/build_manual.mjs` with `CHROME_PATH` pointing to Chrome. Output goes to `dist`.
