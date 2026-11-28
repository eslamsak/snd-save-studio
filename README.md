# SND Save Studio v3.4 — Private Security & Rights Review

> **PRE-RELEASE / PRIVATE REVIEW. Not yet approved for public redistribution or end-user release.**

SND Save Studio is a Python desktop editor for locally stored *Stupid Never Dies* save files. It contains equipment and inventory tools, a read-only completion audit, staged edits and an **Export Verified Copy** workflow.

## Private by design
- The source contains a game-version-specific encryption key and game-derived reference identifiers. Review redistribution rights before making the repository public.
- Windows executable builds, independent malware scanning and real-game validation remain pending.
- No public redistribution licence is asserted.
- Do not commit save files, credentials, backups or private screenshots.

## Run locally (after source upload)
1. Install Python 3 for Windows with Tk support.
2. Open a terminal in the repository folder.
3. Run `py -3 -m pip install -r requirements.txt`.
4. Run `py -3 -m save_editor`.
5. Open **a copy** of your save and use **Export Verified Copy**.

No UE4SS or Cheat Engine is required to run the save editor.

## Project structure
```text
save_editor/       GUI, encryption/parser core, built-in imagery and reference data
assets/            Application icons and branding
docs/              Folder guide, changelog, known limits, security and audit notes
tests/             Source-based automated tests
tools/             Developer inspection and diagnostics
requirements.txt   Python runtime dependencies
START_HERE.md      Additional setup instructions
```

## Public release gate
1. Verify rights to redistribute the key, reverse-engineered fields and other game-derived metadata.
2. Audit all source and data files for personal information and unsafe functionality.
3. Run tests on a clean Windows machine and a backed-up save copy.
4. Scan every ZIP/EXE and retain warnings for investigation, not suppression.
5. Add a source licence only once ownership and permissions are established.
6. Publish transparent release notes, checksums and support instructions.

This repository must stay **private** until review is complete. It does not contain a verified 100%-complete game save.
