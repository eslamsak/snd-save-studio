"""Read-only smoke test: python TEST_REFERENCE_v2.6.py path/to/SlotData00.sav"""
import sys
from pathlib import Path
from collections import Counter
from save_editor.core.snd_core import unwrap, InnerParser
from save_editor.ui.reference_explorer_ui import build_reference_data
from save_editor.core.zombie_receipts_core import summary

def test(path):
    before=path.read_bytes()
    _,plain,head=unwrap(before)
    parser=InnerParser(plain)
    assert 'RmoSlotSaveGame' in head['class']
    assert not parser.warnings, parser.warnings
    d=build_reference_data(parser)
    assert len(d['Equipment'])>0
    assert len(d['Items & organs'])>0
    assert len(d['Gear effects'])>0
    assert len({r['index'] for r in d['Equipment']})==len(d['Equipment'])
    assert len({r['identifier'] for r in d['Zombie receipts']})==len(d['Zombie receipts'])
    assert all(r['details'] for rows in d.values() for r in rows)
    for title,rows in d.items():
        print(f'{title}: {len(rows)} rows')
    print('Rarity distribution:',dict(Counter(x['rarity'] for x in d['Equipment'])))
    print('Equipment with extra effects (>4):',sum(r['effects_count']>4 for r in d['Equipment']))
    print('Purchased Zombie tiers:',summary(parser)['tiers'])
    assert path.read_bytes()==before,'Unexpected source file modification'
    print('PASS — reference data built without editing or rewriting the source save.')

if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('Usage: python TEST_REFERENCE_v2.6.py SlotData00.sav')
    test(Path(sys.argv[1]))
