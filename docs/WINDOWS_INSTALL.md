# Windows quick start — SND Save Studio v3.6 Public Beta

> Experimental / incomplete. The Windows application build and edited-save acceptance by the game have not yet been independently verified. **Always keep backups.**

## Option A — easiest source launcher (requires Python 3)

1. Install Python 3 for Windows with Tcl/Tk support from https://www.python.org/downloads/windows/.
2. Download or clone this repository into a folder, e.g. `Documents/SND_Save_Studio` (NOT inside the game's directory).
3. Double-click **`START_EDITOR.cmd`**.
4. First launch only: review the setup message; approve installing `cryptography` from PyPI into the local `.venv` folder. This step requires internet access.
5. The editor starts. For future use, just double-click **`START_EDITOR.cmd`**.

`RUN_EDITOR.cmd` is an alternative launcher. `SETUP_WINDOWS.cmd` can be used to set up without launching the editor.

## Option B — portable app (no Python needed to run it after building)

**On Windows:** double-click `BUILD_WINDOWS_PORTABLE.cmd`.

Once the build succeeds, open `dist/SND_Save_Studio/` and run `SND_Save_Studio.exe`. **Keep the whole folder together.** Python and internet access are needed for the build, not for launching the resulting app.

**Alternative without local Windows build tools:** in your GitHub repository select **Actions → Build Windows BETA (manual, unsigned) → Run workflow**. Download the build artifact after the workflow completes, extract it, and test the executable. This option produces an **unsigned, unverified test build**, not an official release.

## Option C — single-file EXE (optional)

On Windows double-click `BUILD_WINDOWS_ONE_EXE.cmd`. After a successful build, use `dist/SND_Save_Studio.exe`. Single-file EXEs sometimes start slower and can trigger security checks. **Never bypass antivirus warnings; investigate them.**

## Safely edit a save

1. Close the game completely.
2. Back up `SlotData00.sav` and `SystemData.sav` together.
3. Open a **copy** of one save in Save Studio.
4. Stage edits and review the differences.
5. Choose **Export Verified Copy**, then test that copy in-game after making a backup of the originals.

Experimental abilities, unlocks and progression flags may not be valid. This tool cannot guarantee a genuinely 100%-complete game save.

## Uninstall

- Source installation: delete the extracted project folder. Any `.venv` in that folder is removed with it.
- Portable or one-file EXE: delete the built `dist/` output folder or `.exe`.
- To undo game-save edits, restore your untouched original save backup. Deleting the editor does not undo previously installed edits.

## Troubleshooting

- **Windows cannot find Python:** install Python 3 and its Python launcher (`py`). Reopen the command window and try again.
- **No Tkinter:** reinstall Python with Tcl/Tk enabled.
- **Python dependencies fail:** ensure internet is available for setup, check errors in the command window and rerun setup.
- **EXE build fails:** start with the source launcher, run tests, inspect the error and do not claim a working Windows binary.
- **Antivirus warning:** do not disable protection. Scan and report the exact warning and file hash.

## Quick Add in v3.6
After opening a slot save, use the Organs, Equipment and Recipes tabs. Add records to the in-memory workshop, then click Save New Copy. Open the exported copy to continue ordinary editing. Existing source files are never replaced by Quick Add. A reference save is optional and must have a compatible schema. No private sample is included.
