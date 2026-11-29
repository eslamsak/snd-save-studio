"""Reject invalid requests before any write; no private saves in tests."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from save_editor.core.reference_import import missing_organs,add_organs,ORGANS
from save_editor.core.snd_core import SaveError

class ReferenceImportTests(unittest.TestCase):
    def test_only_organ_identifiers(self):
        self.assertIsNotNone(ORGANS.fullmatch('Inventory.Money.Organs.Weak.Test.1'))
        for value in ('Inventory.Money.Energy','Inventory.Scenario.Test','Inventory.Money.Organs.','Inventory.Money.Organs. X'):
            self.assertIsNone(ORGANS.fullmatch(value))
    def test_quantity_limits_and_duplicate_requests(self):
        for qty in (0,-1,10000,True,'5'):
            with self.assertRaises(SaveError):add_organs(None,None,['x'],qty)
        with self.assertRaises(SaveError):add_organs(None,None,['x','x'],1)
    def test_reject_unobserved_or_existing_id(self):
        with patch('save_editor.core.reference_import.missing_organs',return_value=[]):
            with self.assertRaises(SaveError):add_organs(None,None,['Inventory.Money.Organs.Test'],1)
    def test_class_mismatch(self):
        a=SimpleNamespace(header={'class':'SlotSaveGame'});b=SimpleNamespace(header={'class':'SystemSaveGame'})
        with self.assertRaises(SaveError):missing_organs(a,b)
