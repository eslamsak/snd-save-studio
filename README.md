# SND Save Studio v3.6 — Loot Workshop (Experimental Beta)

A visual, offline save editor for *Stupid Never Dies*: edit existing items, forge equipment, add missing organs, unlock known receipt records and explore your progress. **All previous editing and research workspaces remain available** alongside the new Quick Add workshop.

[Download the latest source ZIP](https://github.com/eslamsak/snd-save-studio/archive/refs/heads/main.zip) · [Windows installation guide](docs/WINDOWS_INSTALL.md) · [What's new](docs/CHANGELOG.md) · [Testing status](docs/RELEASE_STATUS.md) · [Report a bug](https://github.com/eslamsak/snd-save-studio/issues)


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

## Complete feature guide — old tools + new tools

**Quick Add is now the default, not a replacement for the original editor.** Use the sidebar to switch workspaces. Turn off Easy Mode to reveal the full editor, or press **Ctrl+K** to search for a workspace.

| Workspace | What you can do |
|---|---|
| Quick Add — Organs | Add 100 of every known missing organ, or select one and set its quantity. |
| Quick Add — Equipment | Forge a new item from an observed model and rarity; configure four effects with passive, compatible auto or native active presets. Experimental. |
| Quick Add — Recipes | Add missing known purchased-receipt records individually or in bulk. Actual in-game unlocks remain experimental. |
| Overview (Home) | See save information and shortcuts to important tools. |
| Gear Max | Increase eligible existing equipment effect levels in bulk. |
| Bulk edits | Modify supported existing records in batches. |
| Currency & organs | Edit supported money, material, organ and other resource quantities. |
| Skills & experience | Inspect and edit supported skill and experience fields. |
| Items & equipment | Modify supported existing inventory and equipment fields. |
| Equipment Studio | Inspect and configure existing equipment effects and supported triggers. |
| Effects Library | Browse observed effect IDs, descriptions and conditions. |
| Zombie receipts | Inspect and edit supported zombie skill receipt records. Experimental edits require testing. |
| Progression Studio | Read-only milestone audit and key-aware save comparison; experimental reference-based missing-organ import. |
| Story & stats | Inspect story and statistical records; edits to progression fields are risky and unverified. |
| Game settings | Inspect/edit supported settings in SystemData.sav. |
| Ability flags | Experimental ability records; not a guaranteed unlock tool. |
| Reference Explorer | Browse and search observed equipment, inventory and reference IDs. |
| Field Atlas & compare | Inspect parsed fields and advanced save information. |
| Review & export | Review staged regular edits, validate and export an encrypted copy; backup/restore controls are retained. |

### One important workflow detail

Quick Add and regular editing currently use **separate staged-edit sessions**. To combine them, complete your Quick Add changes, click **Save New Copy**, then open that exported copy and use Gear Max, Currency & organs or another regular tool. Review/export those changes to another copy. A unified save session is planned but not implemented. Do not overwrite the only original save.

### Navigation shortcuts

- **Ctrl+K:** find and switch workspaces.
- **Ctrl+F:** focus search in the current workspace, where supported.
- **Ctrl+R:** review regular staged edits.
- **F1:** keyboard help.

## Community testing and feedback

Thanks to the community tester who provided an earlier backup and a main-story-completed reference save. Comparing these files helped expand the known organ/receipt catalogue and identify the collected-equipment record structure. Private saves and raw comparison reports are not distributed.

Please test using backed-up saves and report the game version, Windows version, selected item/model/rarity, effects or receipts added, exact steps and what happens when loading the exported copy in the game. Especially useful: whether new items appear, whether four effects actually work, and whether purchased-receipt records unlock the expected recipes. **Do not post private save files or personal identifiers.**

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
