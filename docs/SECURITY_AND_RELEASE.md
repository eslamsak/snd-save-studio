# Security and release checklist

## Private review only
This project currently contains a game-derived encryption key and identifiers. Keep the GitHub repository **private** pending a redistribution-rights review.

## Save safety
- Stage edits before writing; no automatic original overwrite.
- Default to creating a new output file.
- Verify encrypted exports and preserve backups.
- Validate a modified copy in the actual game before calling the editor production-ready.
- The completion audit cannot certify that a save represents 100% game completion.

## Windows distribution
- Prefer a portable folder build once independently tested.
- Publish auditable source, dependency versions and file checksums.
- Scan generated executables and ZIPs using reputable tools.
- Do not disable scanning, obfuscate binaries or treat a detection as necessarily false.
- No telemetry, updater or network dependency should be added without explicit review.

## Before public release
1. Confirm asset, key and reference-data redistribution rights.
2. Run source security review and automated tests.
3. Test the Windows GUI and save import/export on a clean Windows machine.
4. Verify original saves remain unchanged using SHA-256.
5. Scan compiled builds, resolve detections and document remaining limitations.
6. Publish actual instructions and changelog, not promises of untested features.
