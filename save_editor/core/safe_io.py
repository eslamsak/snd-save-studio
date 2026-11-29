"""Conservative filesystem operations for user-controlled offline save data."""
from __future__ import annotations
import hashlib
import os
from pathlib import Path
from .snd_core import unwrap, InnerParser, SaveError

def assert_source_unchanged(path: Path, expected_sha256: str) -> None:
    if path is None or not path.is_file():
        raise SaveError('The original save is no longer available. Reload the save before exporting.')
    actual=hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != expected_sha256:
        raise SaveError('Save changed on disk after opening. Reload it to avoid using stale edits.')

def write_verified_new_copy(destination: Path, encrypted: bytes) -> Path:
    """Never overwrites. Checks crypto and re-parses after disk write. Cleans partial files."""
    destination=Path(destination)
    if destination.suffix.lower()!='.sav':raise SaveError('File extension must be .sav')
    # In-memory validation before creating any file.
    _, clear, _=unwrap(encrypted)
    InnerParser(clear)
    fd=None;created=False
    try:
        with destination.open('xb') as f:
            created=True
            f.write(encrypted)
            f.flush()
            os.fsync(f.fileno())
        saved=destination.read_bytes()
        if saved!=encrypted:raise SaveError('The saved copy is not byte-identical to the validated output.')
        _, clear_again, _=unwrap(saved)
        if clear_again!=clear:raise SaveError('The saved copy failed encrypted round-trip verification.')
        # Identical plaintext was already fully parsed before writing.
        return destination
    except BaseException:
        if created:
            try:destination.unlink(missing_ok=True)
            except OSError:pass
        raise
