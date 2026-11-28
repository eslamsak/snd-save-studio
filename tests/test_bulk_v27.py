"""Usage: python TEST_BULK_v2.7.py PATH_TO_SLOT_DATA.sav; read only, no writes."""
import sys
from pathlib import Path
from save_editor.core.snd_core import unwrap, wrap, InnerParser, apply_changes
from save_editor.core.bulk_workshop_core import (all_skill_records,inventory_counts,planned_inventory_changes,build_gear_plans)
from save_editor.core.gear_effects_lab import inventory,apply_effect_plans,get_effect_specs

def main(path):
    original=Path(path).read_bytes()
    wrapper,plain,_=unwrap(original)
    p=InnerParser(plain)
    assert not p.warnings
    assert any(x['category']=='Organs' for x in inventory_counts(p))
    organs=planned_inventory_changes(p,{},100,'Organs')
    patched=apply_changes(plain,p,organs)
    p1=InnerParser(patched)
    ids=[g['index'] for g in inventory(p) if g['equipped']]
    plans=build_gear_plans(p,ids,3,100)
    edited=apply_effect_plans(patched,p1,plans)
    encrypted=wrap(wrapper,edited)
    _,reopened,_=unwrap(encrypted)
    parser=InnerParser(reopened)
    assert not parser.warnings
    assert all(parser.pathmap[k].value==100 for k in organs)
    assert all(get_effect_specs(parser,idx)==plan for idx,plan in plans.items())
    assert Path(path).read_bytes()==original, 'Original file was modified'
    print(f'PASS: encrypted roundtrip, {len(organs)} organ changes, {len(plans)} selected gear, {sum(map(len,plans.values()))} effects; {len(all_skill_records(p))} observed database records. Original unchanged.')

if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('Usage: python TEST_BULK_v2.7.py SlotData00.sav')
    main(sys.argv[1])
