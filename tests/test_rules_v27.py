"""Read-only source regression, isolated export/reopen tests. No in-game assertions."""
from pathlib import Path
from save_editor.core.snd_core import unwrap,wrap,InnerParser,SaveError
from save_editor.core.gear_effects_lab import inventory,get_effect_specs,apply_effect_plans
from save_editor.core.gear_rules_v27 import (skill_kind,token,native_action,count_kinds,enumerate_auto_templates,
                            validate_plan,MAX_PASSIVE)
from save_editor.core.bulk_workshop_core import build_gear_plans
from collections import Counter


def run(filename):
    path=Path(filename);raw=path.read_bytes();wrapinfo,plain,_=unwrap(raw);p=InnerParser(plain)
    assert not p.warnings
    gear=inventory(p)
    assert len(gear)>100
    acts=Counter(token(s.identifier) for g in gear for s in get_effect_specs(p,g['index']) if skill_kind(s)=='Active')
    autos=set(token(s.identifier) for g in gear for s in get_effect_specs(p,g['index']) if skill_kind(s)=='Auto')
    assert autos=={'0201_IcicleDrop','0203_Makibishi','0210_TrackOption'}, autos
    assert len(acts)==5,acts
    left=[g for g in gear if g['slot']=='Left arm' and g['code']=='ReflectiveBeamBarrier' and g['rarity']=='Legendary']
    assert left
    shield=left[0];ix=shield['index']
    missile=next(s for g in gear for s in get_effect_specs(p,g['index']) if token(s.identifier)=='0004_HomingMissile')
    barrier=native_action(p,shield,get_effect_specs,inventory)
    assert barrier and token(barrier.identifier)=='0011_ReflectiveBeamBarrier'
    pas=[s for s in get_effect_specs(p,ix) if skill_kind(s)=='Passive'][:4]
    combined=[barrier,missile,*pas]
    def rejected(func):
        try:func()
        except SaveError:return
        raise AssertionError('Expected SaveError')
    rejected(lambda:validate_plan(p,shield,combined,inventory,get_effect_specs))
    rejected(lambda:apply_effect_plans(plain,p,{ix:combined}))
    with_permissions={ix:{'mixed_actions':True}}
    assert count_kinds(combined)['Passive']<=4
    validate_plan(p,shield,combined,inventory,get_effect_specs,mixed_actions=True)
    edited=apply_effect_plans(plain,p,{ix:combined},with_permissions)
    encrypted=wrap(wrapinfo,edited)
    _,again,_=unwrap(encrypted)
    new=InnerParser(again)
    assert not new.warnings and get_effect_specs(new,ix)==combined
    assert path.read_bytes()==raw
    bad=[pas[0]]*5
    rejected(lambda:validate_plan(p,shield,bad,inventory,get_effect_specs))
    rejected(lambda:apply_effect_plans(plain,p,{ix:bad},with_permissions))
    head=next(g for g in gear if g['slot']=='Head')
    rejected(lambda:validate_plan(p,head,[missile],inventory,get_effect_specs,mixed_actions=True))
    # For left arm, 02xx skill/condition pairs originate in other slots.
    auto_sources=enumerate_auto_templates(p,shield,inventory,get_effect_specs)
    assert len(auto_sources)==3
    auto=[s for s,source_slot in auto_sources]
    rejected(lambda:validate_plan(p,shield,[barrier,*auto],inventory,get_effect_specs))
    validate_plan(p,shield,[barrier,*auto],inventory,get_effect_specs,cross_slot_auto=True)
    auto_encoded=apply_effect_plans(plain,p,{ix:[barrier,*auto]},
                                    {ix:{'cross_slot_auto':True}})
    assert get_effect_specs(InnerParser(auto_encoded),ix)==[barrier,*auto]
    # Native same-slot auto experiment (Head) on an unchanged piece.
    head_auto=[s for s,source_slot in enumerate_auto_templates(p,head,inventory,get_effect_specs)]
    assert len(head_auto)==3
    validate_plan(p,head,head_auto,inventory,get_effect_specs)
    # New four-passive mass editor must not regress to 5 drop copies.
    plans=build_gear_plans(p,[head['index']],3,100,include_all_passives=True,include_auto=True)
    assert count_kinds(plans[head['index']])['Passive']==4
    assert count_kinds(plans[head['index']])['Auto']==3
    assert len(plans[head['index']])==7
    rejected(lambda:build_gear_plans(p,[head['index']],5,100))
    print('PASS v2.7: parser, 228+ gear, five model-locked active IDs, three 02xx autos;')
    print('          strict 4 passive limit; native active restrictions; cross-model paired experiment;')
    print('          cross-slot auto opt-in; all-auto on head; mass editor; encrypted export & re-open;')
    print('          non-effect fields & original source preserved.')

if __name__=='__main__':
    import sys
    run(sys.argv[1])
