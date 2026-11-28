# Start here — SND Save Studio v3.4 Experimental Beta

**This software is under development. It is not fully validated in Windows or the latest game version.**

## Run (Windows)
1. Install Python 3 for Windows with Tcl/Tk support.
2. Download and extract this repository to a new folder outside the game directory.
3. Double-click `START_EDITOR.cmd`. Confirm first-run dependency installation when asked.
4. Once open, work on a copy of your game save and use `Export Verified Copy`.

## Optional app without Python at runtime
- On Windows, double-click `BUILD_WINDOWS_PORTABLE.cmd` to build a standalone folder in `dist/SND_Save_Studio/`.
- Or use `BUILD_WINDOWS_ONE_EXE.cmd` for an optional single executable.
- GitHub Actions also contains a manually triggered portable Windows test build.

Built binaries are **unsigned and not independently scanned**. No prebuilt verified executable is included. Do not bypass antivirus warnings.

Read `docs/WINDOWS_INSTALL.md` and `docs/RELEASE_STATUS.md` for detailed directions and the known limitations. No complete-save or achievement unlock is guaranteed.
