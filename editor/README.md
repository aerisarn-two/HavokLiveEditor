# Windows x64 build and archive check

The SKSE plugin calls `HleRun` on a background thread when the user opens Creature tools. This entry point is linked into the DLL. The picker, hook installation, actor selection, live sampling and rendering are native. The .NET 9 NativeAOT library owns the archive reader, editor manifests, file watcher and save journals. It consumes typed HKSK and HKX2 APIs directly. `Mopper.Native` is excluded. No CLR installation is required.

Use the Visual Studio x64 developer prompt with MSVC, Windows SDK, CMake, Ninja, .NET 9 SDK and a matching **static CRT** CommonLibSSE-NG installation. The [build workflow](../.github/workflows/build.yml) gives the pinned source checkout, submodules, vcpkg manifest and triplet for a clean build. From the repository root with installed dependencies:

```powershell
dotnet publish editor/Editor.csproj -c Release -r win-x64 -o aot
cmake -S native -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded "-DHLE_EDITOR=$pwd/aot"
cmake --build build --target HavokLiveEditor
cmake --install build --prefix dist --component plugin
```

`aot` contains intermediate link inputs. Install only the `plugin` component. Omitting `HLE_EDITOR` selects the local research build with the file-backed session ABI.

For the optional test, build `hle_check` and pass the stock **Skyrim - Animations.bsa** as its only argument. It creates a disposable Data directory in the Windows temp directory and copies the archive. It verifies the native entry point, HorseProject manifests, curve, travel, synchronized HitFrame, MovingAttack and interleaved HKX writes and reverse restores. The synthetic transform array in this test does not exercise Skyrim's live sampler.

The Behavior checks add a transition, a nested state with a hit modifier and a separately referenced branch in three independent sessions. They reject an invalid event and a child path created after indexing, reopen the saved two-file project, and restore the archive-only layout. The journal stores a zero-length before image for a newly created file. An existing loose or packaged asset cannot be claimed as a new file.

The archive check also exchanges a baked FBX, rejects a stale working HKX and opens the DogProject calibration manifest. The IDLE fixture supplies a synthetic master and a loaded-winner snapshot. It moves a child to first place, tests an absent and a moving target, rejects a missing source and invalid edits, then reopens both overrides. Restore must refuse an enabled ESP and remove the disabled one. CI builds this harness; run it locally with the archive for the full check.

```powershell
cmake --build build --target hle_check
build\hle_check.exe "C:\Games\Skyrim Special Edition\Data\Skyrim - Animations.bsa"
```
