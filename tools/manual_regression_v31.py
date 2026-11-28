from pathlib import Path
from unittest.mock import patch
from save_editor.app import CompleteSaveEditor,TAB_RAW,TAB_GEAR_MAX,TAB_GEAR_LAB,TAB_SETTINGS,TAB_REVIEW
from save_editor.core.field_atlas import field_status,validate_edit
from save_editor.core.snd_core import unwrap,InnerParser,SaveError
import sys,time
slot,system=map(Path,sys.argv[1:3]);before=slot.read_bytes();app=CompleteSaveEditor();app.geometry('1480x920');app.load(slot);app.update()
app.switch_tab(TAB_RAW);app.update();atlas=app.workspace.winfo_children()[0];assert len(atlas.rows)==16698 and len(atlas.tree.get_children())==100
atlas.q.set('PersistentGrowProgress');time.sleep(.17);app.update();assert len(atlas.filtered)>0
atlas.q.set('PlayerGrow.TotalExp');time.sleep(.17);app.update();assert len(atlas.filtered)==1
atlas.tree.selection_set(atlas.tree.get_children()[0]);app.update();n=atlas.current;assert field_status(n)=='Growth counter';atlas.val.set(str(n.value+1));atlas.stage();assert app.changes[n.path]==n.value+1
for n in app.parser.nodes:
 if field_status(n) in ('Locked metadata','Fixed sentinel'):
  try:validate_edit(n,0,True)
  except SaveError:pass
  else:raise AssertionError(n.path)
app.changes.clear();app.switch_tab(TAB_GEAR_MAX);app.update();page=app.workspace.winfo_children()[0];assert len(page.items)==449
page.rarity.set('Legendary');time.sleep(.17);app.update();assert len(page.filtered)==221;page.select_page();page.turn(1);app.update();assert len(page.selected)==80
page.rarity.set('All rarities');time.sleep(.17);app.update();page.tree.selection_set(page.tree.get_children()[0]);app.update();app.lift();app.update()
if len(sys.argv)>3:
 from PIL import ImageGrab
 ImageGrab.grab(bbox=(0,0,1480,920)).save(sys.argv[3])
with patch('tkinter.messagebox.askyesno',return_value=True):page.stage('all')
assert len(app.changes)==1108;out=app._build_validated_save();assert out!=before and slot.read_bytes()==before
app.changes.clear();app.switch_tab(TAB_GEAR_LAB);app.update();assert app.workspace.winfo_children()[0].gear_tree.get_children()
app.load(system);app.update();assert app.active_tab.get()==TAB_SETTINGS;app.switch_tab(TAB_RAW);app.update();assert len(app.workspace.winfo_children()[0].rows)==29
app.destroy();print('PASS: full Atlas, search, scalar staging, metadata/sentinel locks, Gear Max filters/multiselect, 1108 upgrades, encrypted save validation, custom gear, SystemData')
