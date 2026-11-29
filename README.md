# SND Save Studio v3.6 — Loot Workshop (Experimental Beta)

**Under development — not finished or fully tested.** Always back up both game saves. Structural and cryptographic verification is not proof of in-game compatibility. This is not a verified 100% completion editor.

## Start in three steps

1. Install [Python 3 for Windows](https://www.python.org/downloads/windows/) with Tcl/Tk and the Python launcher (`py`).
2. Extract the project to a new folder, outside the game installation.
3. Double-click **START_EDITOR.cmd**. First-run setup asks before installing dependencies in a local `.venv`. After setup the editor works offline.

Close the game and back up `SlotData00.sav` and `SystemData.sav`. Use **Find save** or **Open save** to load a copy of your slot save.

## Quick Add — the default screen for a slot save

| Tab | What to do |
|---|---|
| **Organs** | Click **Add 100 of all missing organs**, or choose a missing organ from the dropdown and enter a quantity. Existing quantities are untouched. |
| **Equipment** | Choose type, observed rarity and model. Choose the four-passive preset, three passives plus a compatible auto, or three passives plus the model's native active. Adjust skills using the four dropdowns, choose a level and click **Add Equipment**. |
| **Recipes** | Click **Unlock all known missing receipts (beta)** or select an individual receipt. This adds purchased-receipt records; actual unlock behaviour is unverified. |

Add as many supported records as needed, then use **Save New Copy** once. Review additions is optional. The original is never overwritten by Quick Add. Opening another workspace or save with unsaved workshop additions prompts before discarding. To combine Quick Add with regular edit tools, export and open your new copy first.

### What equipment creation actually does

New items use a complete, observed eight-field collected equipment record. Type/model and rarity are selected only from compatible unequipped templates with empty preset links. Score, recorded drop layer and state flags are retained; the effect array is rebuilt using real, observed ID/trigger/level record structures. The new item is unequipped. Active actions are limited to native compatible models; automatic effects require a same-slot observation. Four-slot equipment and arbitrary combinations are **experimental**, even if the serializer accepts them. Passive recommendations are heuristics, not proven optimal builds. Avoid removing a left-arm model's native action unless testing deliberately.

The bundled known-ID catalogue contains 49 observed organ IDs and 128 purchased-receipt IDs, plus the older built-in reference catalogues. It is not a complete game database. **Load optional reference** extends choices from a compatible locally supplied save. Reference saves are not bundled, and donor quantities, account metadata and progression records are not copied.

## Other tools

Existing Gear Max, wallet, equipment editing, bulk edits, reference explorer, skill tools, Field Atlas and the read-only Progression Studio remain available. Advanced mode reveals research tools and experimental ability records. Compare saves privately; do not publish personal saves or comparison reports.

## Optional EXE builds

| Option | Run on Windows | Output |
|---|---|---|
| Portable (recommended) | `BUILD_WINDOWS_PORTABLE.cmd` | `dist/SND_Save_Studio/SND_Save_Studio.exe` and support files; keep together |
| Single EXE | `BUILD_WINDOWS_ONE_EXE.cmd` | `dist/SND_Save_Studio.exe` |
| GitHub Actions | Manual Windows beta workflow | Unsigned portable test artifact |

Python is needed for building, not for running a successfully compiled app. No prebuilt, independently verified EXE is supplied. Never ignore antivirus warnings. See [Windows guide](docs/WINDOWS_INSTALL.md).

## Validation and privacy

22 automated source tests passed. Private integration tests exercised organs, purchased receipts and all three equipment presets against two real slot saves, checked every pre-existing parsed scalar, verified encrypted round-trips and exclusive new-file export, and confirmed original file hashes stayed unchanged. Tk GUI smoke testing was performed at 1020×700 and 1180×780 in the development environment. Windows builds, malware scanning, in-game acceptance and complete catalogue coverage are still pending. See [release status](docs/RELEASE_STATUS.md).

Original comic-style icons are included; no extracted game sprites, tester saves, or private reports are bundled. Source is available for inspection; game-derived encryption/reference-data rights remain under review and no unrestricted redistribution licence is asserted. Unofficial community project.
