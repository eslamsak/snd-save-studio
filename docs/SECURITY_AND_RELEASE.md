# Safety, security and public release

## What this program does

It edits local encrypted UE-format save files *only on user request*. The app's first-party source contains no deliberate telemetry, network calls or automatic updater. Installing Python dependencies or building an EXE **does** require internet access; the app itself is designed to work offline. There is no malware/security warranty and no completed independent antivirus scan.

## Safety controls

- Stage edits in memory; no auto-write to original.
- Export a new, non-overwriting `.sav` by default, with pre-write parse plus post-write crypto and byte-identity verification.
- Direct installation checks that source has not changed, verifies a timestamped backup, and requires explicit confirmation with `APPLY`.
- Restore also checks save type and preserves another backup.
- Experimental unlock or ID modifications remain advanced and may break progress.
- Progression Studio compares saved records but cannot prove 100% completion. The experimental missing-organ import creates a separate copy, validates existing scalars and imports only selected observed organ identifiers; game acceptance remains unverified. Private reference saves and reports stay local.

## Nexus/Windows release process

1. Audit `save_editor/data/` and `docs/` for redistribution rights (especially extracted/derived game keys or metadata).
2. Publish source via a reviewable repository; do not promise an open-source licence unless you choose one.
3. Use a clean Windows machine to build `BUILD_WINDOWS_PORTABLE.cmd`, not a third-party binary repacker.
4. Verify with a Windows test copy of SlotData00.sav and SystemData.sav; confirm original hashes unchanged.
5. Scan every generated ZIP and EXE with reputable malware scanners; false positives are not automatically harmless.
6. Code-sign with an appropriate publisher certificate if available.
7. Provide SHA-256 hashes, dependency versions, instructions, and screenshots in the release notes.
8. Allow Nexus's review of quarantined files, do not rename or repackage merely to evade the scan.

## Source versus executable

- **Clean source ZIP:** most transparent, but requires users to install Python and dependency.
- **Compiled onedir folder:** easiest daily use, quick startup, but shipping an unsigned executable requires AV review.
- **One-file EXE:** convenient, slower cold start and not inherently more secure.

The original fantasy illustration and icon sprites were generated for this program and are not ripped from the game. Existing game-format analysis might involve other protected content: permission review remains mandatory before public distribution.
