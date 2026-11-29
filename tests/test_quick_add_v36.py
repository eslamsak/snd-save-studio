"""Offline tests without shipping private player saves."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from save_editor.core.quick_add import known_catalog, recommended, add_known_organs, add_known_receipts, create_gear, RARITIES
from save_editor.core.gear_effects_lab import EffectSpec
from save_editor.core.reference_import import ORGANS
from save_editor.core.zombie_receipts_core import split_tier
from save_editor.core.snd_core import SaveError
from save_editor.ui.workspace_shell import NavigationSidebar
from save_editor.ui.quick_add_ui import QuickAddPage

class QuickAddTests(unittest.TestCase):
    def test_catalog_is_only_generic_ids(self):
        c=known_catalog();self.assertTrue(c['organs']);self.assertTrue(c['purchased_receipts'])
        self.assertEqual(set(c),{'note','organs','purchased_receipts'})
        self.assertTrue(all(ORGANS.fullmatch(x) for x in c['organs']))
        self.assertTrue(all(split_tier(x) for x in c['purchased_receipts']))
        self.assertEqual(len(c['organs']),len(set(c['organs'])))
        self.assertEqual(len(c['purchased_receipts']),len(set(c['purchased_receipts'])))
    def test_missing_id_and_quantity_rejected(self):
        for qty in (0,10000,True,'100'):
            with self.assertRaises(SaveError):add_known_organs(None,['x'],qty)
        with patch('save_editor.core.quick_add.organ_catalog',return_value=['x']):
            for tags in (['x','x'],['unknown'],[]):
                with self.assertRaises(SaveError):add_known_organs(None,tags,100)
        with patch('save_editor.core.quick_add.receipt_catalog',return_value=['x']):
            for tags in (['x','x'],['unknown'],[]):
                with self.assertRaises(SaveError):add_known_receipts(None,tags)
    def test_recipe_and_organ_labels(self):
        self.assertEqual(QuickAddPage.organ_label('Inventory.Money.Organs.Boss.SnowQueen'),'Boss • Snow Queen')
        self.assertEqual(QuickAddPage.receipt_label('LevelUpReceipt.Receipt.CriticalUp.Legendary'),'Critical Up • Legendary')
        self.assertIn('Quick Add',NavigationSidebar.SIMPLE_TABS)
    def test_four_passives_and_native_action_presets(self):
        constant='Equipment.EffectCondition.09_Special.0901_InConstantBuff'
        specs=[EffectSpec('Equipment.Effect.08_General.Test'+str(i),constant,1) for i in range(4)]
        specs += [EffectSpec('Equipment.Effect.00_Active.0009_CircualSaw','None',-1)]
        options={(s.identifier,s.trigger):(None,0,i,s) for i,s in enumerate(specs)}
        self.assertEqual(len(recommended(options,'Passive')),4)
        chosen=recommended(options,'Active');self.assertEqual(len(chosen),4);self.assertEqual(chosen[-1][0],specs[-1].identifier)
        self.assertEqual(recommended(options,'Auto'),[])
    def test_gear_invalid_selection_and_level_rejected(self):
        for level in (0,101,True):
            with self.assertRaises(SaveError):create_gear(None,None,(),[],level)
        with patch('save_editor.core.quick_add.gear_templates',return_value={}):
            with self.assertRaises(SaveError):create_gear(None,None,('Head','Legendary','invented'),[],100)

if __name__=='__main__':unittest.main()
