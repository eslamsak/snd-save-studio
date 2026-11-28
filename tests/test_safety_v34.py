from __future__ import annotations
import unittest
import tempfile
from pathlib import Path
from save_editor.core.safe_io import assert_source_unchanged,write_verified_new_copy
from save_editor.core.snd_core import SaveError
from tools.release_audit import inspect

class SafetyTests(unittest.TestCase):
    def test_hash_detects_changed_original(self):
        import hashlib
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'SlotData00.sav';p.write_bytes(b'original')
            h=hashlib.sha256(b'original').hexdigest()
            assert_source_unchanged(p,h)
            p.write_bytes(b'changed')
            with self.assertRaises(SaveError):assert_source_unchanged(p,h)
    def test_invalid_export_does_not_create_file(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.sav'
            with self.assertRaises(Exception):write_verified_new_copy(p,b'not a save')
            self.assertFalse(p.exists())
    def test_exclusive_save_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.sav';p.write_bytes(b'existing')
            with self.assertRaises(Exception):write_verified_new_copy(p,b'invalid')
            self.assertEqual(p.read_bytes(),b'existing')
    def test_public_tree_hygiene(self):
        self.assertEqual(inspect(Path(__file__).resolve().parents[1]),[])

if __name__=='__main__':unittest.main()
