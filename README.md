# SND Save Studio v3.4 — Experimental Public Beta

> **⚠️ BETA / UNDER DEVELOPMENT — NOT FULLY TESTED.** The app may contain bugs or produce save changes not accepted by the game. Keep backups. This project **does not provide or certify a 100%-complete game save**.

A graphical Windows-oriented editor for locally stored *Stupid Never Dies* save files. It includes equipment and inventory editing, a read-only completion audit, visual Easy/Advanced workspaces, staged changes and **Export Verified Copy**.

## Start in 3 steps

1. Install **Python 3 with Tcl/Tk** from https://www.python.org/downloads/windows/.
2. Download this repository via **Code → Download ZIP**, then extract it to a new folder (not inside the game installation).
3. Double-click **`START_EDITOR.cmd`**. On the first run, approve local setup of the `cryptography` dependency. The editor then opens.

The old **`RUN_EDITOR.cmd`** also works. Setup installs into a folder-local `.venv`, not system-wide. See [simple Windows setup and uninstall instructions](docs/WINDOWS_INSTALL.md).

## Want an EXE instead?

| Option | What to run | Output |
|---|---|---|
| **Portable folder (recommended)** | `BUILD_WINDOWS_PORTABLE.cmd` | `dist/SND_Save_Studio/SND_Save_Studio.exe` plus required files |
| Single-file EXE | `BUILD_WINDOWS_ONE_EXE.cmd` | `dist/SND_Save_Studio.exe` |
| GitHub build (test artifact) | Actions → **Build Windows BETA (manual, unsigned)** → Run workflow | Unsigned portable Windows ZIP artifact |

**No prebuilt, independently verified EXE is currently published.** Windows builds are unsigned, may attract antivirus warnings, and require independent scanning and real-game tests before being labelled stable. Do not ignore security alerts.

## Editing safely

1. Close the game.
2. Make a separate backup of **both** `SlotData00.sav` and `SystemData.sav`.
3. Open a copy of the save in the editor.
4. Stage edits and check the review screen.
5. Use **Export Verified Copy**, never directly overwrite the only original.
6. Test the exported save in the game only after preserving the original backups.

This editor is designed to operate offline after dependency installation. No UE4SS or Cheat Engine is required.

## What's included

- Equipment editor, Gear Max, skill/effect tools and inventory utilities.
- Reference explorer and Field Atlas.
- Original visual dashboard, artwork and icons.
- Backups, review and non-overwriting encrypted export.
- **Read-only** completion audit (not a 100% completion generator).
- Windows CMD launcher, optional EXE builders, and automated source tests.

## Folder structure

```text
START_EDITOR.cmd              Double-click to start; offers first-run setup
SETUP_WINDOWS.cmd             First-run environment setup only
RUN_EDITOR.cmd                Alternative launcher
BUILD_WINDOWS_PORTABLE.cmd    Optional portable EXE build
BUILD_WINDOWS_ONE_EXE.cmd     Optional single-file EXE build
requirements.txt              Runtime dependency
requirements-build.txt        Optional build dependency
launch_snd.py                 Windows packaging entry point
save_editor/                  App, UI, parser, reference data and artwork
assets/                       App icon
docs/                         Setup, limitations, security and changelog
tests/                        Automated source tests
tools/                        Development / release inspection tools
.github/workflows/            Manually triggered Windows test build
```

## Current testing status

**Development-environment validation:** 10 source tests passed and the package hygiene audit reported no user save files or compiled binaries.

**Still required:** clean Windows EXE build, independent malware scan, current-game save acceptance tests, compatibility review and rights review of game-derived data/encryption key.

Read the detailed [Beta Release Status](docs/RELEASE_STATUS.md) and [Security & Release Checklist](docs/SECURITY_AND_RELEASE.md).

## Feedback and security

Report reproducible errors with your game version, Windows version, error text and editor version. **Do not post personal save files or screenshots revealing personal data.** Source is available for inspection, but **no open-source redistribution licence is currently granted**; rights to certain game-derived data are under review.

Unofficial community project; not affiliated with the game publisher, GitHub or Nexus Mods.
