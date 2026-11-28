# SND Save Studio v3.4 — Experimental source beta

**What is included:** Python GUI/parser source, original UI art/icons, tests, documentation, Windows CMD start/setup scripts and optional Windows EXE build scripts.

**What is NOT included:** a precompiled EXE, game save files, user backups, game-sprite extractions, or nested third-party installers.

## Windows quick start

1. Install Python 3 with Tcl/Tk.
2. Extract the repository ZIP to a new folder (not your game directory).
3. Double-click `START_EDITOR.cmd` and confirm installing required dependencies into the local `.venv` environment.
4. Use `Export Verified Copy` and maintain an untouched save backup.

Optional: double-click `BUILD_WINDOWS_PORTABLE.cmd` to produce the portable folder build, or `BUILD_WINDOWS_ONE_EXE.cmd` for a single-file EXE. These produce **unsigned, unverified** executables; scan and test before sharing.

The project is incomplete and is provided for testing/feedback, not as a guaranteed safe universal game save editor. Review `docs/RELEASE_STATUS.md`.

The source contains game-derived encryption data and reference identifiers; redistribution rights need assessment before a final public release.
