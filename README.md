# SND Save Studio v3.4 — Private Security & Rights Review

> **Status: PRE-RELEASE / PRIVATE REVIEW. Not yet approved for public redistribution or end-user release.**

SND Save Studio is a Python desktop application for editing locally stored saves from *Stupid Never Dies*. It includes a graphical editor, staged changes, equipment/inventory tools, completion audit, and an export-verified-copy workflow.

## Why this repository is private

- Source contains a **game-version-specific encryption key** and game-derived reference identifiers. Publishing rights must be reviewed before making this public.
- Windows executable builds, independent malware scans and validation inside the actual game are pending.
- No licence granting public redistribution of this repository is currently asserted.

## Quick start (for trusted development/review only)

1. Install Python 3 (with tkinter).
2. Open a terminal in this repository folder.
3. Run `py -3 -m pip install -r requirements.txt` on Windows.
4. Run `py -3 -m save_editor`.
5. Keep original saves backed up. Use **Export Verified Copy** instead of overwriting originals.

No UE4SS or Cheat Engine is required to run the save editor.

## Repository layout

```text
save_editor/       GUI, encryption/parser core, built-in imagery and reference data
assets/            Application icons and branding
docs/              Folder guide, change log, known limits, security and audit notes
tests/             Source-based automated tests
tools/             Developer inspection and diagnostics
requirements.txt   Python runtime dependencies
START_HERE.md      Additional setup instructions
```

## Public release gate

1. Verify rights to redistribute the key, reverse-engineered fields and other game-derived metadata.
2. Audit all source and data files for personal information and unsafe functionality.
3. Run tests on a clean Windows machine and a backed-up save copy.
4. Scan any ZIP and Windows executable for malware; do not suppress warnings.
5. Add a deliberate source licence only once ownership/permissions are established.
6. Publish transparent release notes, checksums and support/bug-report instructions.

This review package deliberately excludes Windows batch launchers, compiled EXEs, DLLs, player `.sav` files, and save-comparison history. It is not a verified 100%-complete game save.
