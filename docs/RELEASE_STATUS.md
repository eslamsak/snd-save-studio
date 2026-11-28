# Public Beta — What works, what is still experimental

**Version:** 3.4 beta — source release. **Not finished.**

## Available in the current source
- Visual Easy and Advanced workspaces, navigation icons and dashboard artwork.
- Local save inspection, equipment and inventory editors, Field Atlas and read-only completion audit.
- Staged changes, separate encrypted save export, post-write verification, backup-before-direct-install protection.
- A double-click Windows CMD launcher and optional portable / one-file Windows EXE build scripts.

## Verified in the available development environment
- Ten automated source tests passed locally on 28 November 2026 after adding the Windows launcher tests.
- Source archive hygiene audit passed: no private `.sav` files, compiled executables, DLLs or nested archives.
- The original parser/export implementation was tested against locally available save copies in earlier development; results do not prove compatibility with every game version.

## NOT verified / not guaranteed
- Windows portable and single-EXE binary builds have not been independently built/scanned/tested for this repository revision.
- The current game's acceptance of all edited saves remains unverified.
- Full completion, every story unlock, achievements, items and skills are **not** certified. The completion audit is read-only.
- Compatibility with future patches, Steam cloud saves or other mod loaders is not guaranteed.
- This project does not have a public redistribution licence or approval for game-derived reference identifiers/key yet; publishing the code does not establish those rights.

## How to help test
1. Use a copy of your save; never supply a personal save publicly.
2. Record game version and OS version.
3. Report the reproducible steps, tool version, error text and whether the file remained readable.
4. Do not upload screenshots showing private file paths or sensitive personal data.

Feedback and contributions are welcome, but please do not represent this project as a finished, fully validated or malware-free release.
