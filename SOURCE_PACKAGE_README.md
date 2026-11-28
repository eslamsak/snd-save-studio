# SND Save Studio v3.4 — source-only package

**What is included:** Python GUI and parser sources; original decorative sprites; tests and documentation; editable references.

**What is not included:** Windows launcher scripts, prebuilt executables, game save files, user backups, nested ZIPs, or game sprite extractions.

## Run using Python 3

```powershell
py -3 -m pip install -r requirements.txt
py -3 -m save_editor
```

Optional isolated install: `py -3 -m venv .venv` and then `.venv\Scripts\python.exe -m pip install -r requirements.txt`. Run with `.venv\Scripts\python.exe -m save_editor`.

The full Windows **Build Kit** package provides guided `SETUP_WINDOWS.cmd` and portable/one-file EXE builds.

Opening and editing is not the same as writing: use Review & Save → **Export Verified Copy** to create a separate validated file.

## Reviewer note

The program uses `cryptography` for AES and checks local processes with Windows `tasklist` before modifying an installed save. No deliberate network/telemetry functions are in the GUI source. Source contains a game-derived key used to parse files; verify redistribution rights before publication. This package has **not** been independently antivirus scanned or tested against the live Windows game.
