"""v2.7 OT effect policy, derived from observed 2026-11-03 save records.

Do not conflate true 02xx auto actions with condition-triggered 08xx/10xx
buffs. The game's internal runtime compatibility and stacking remain untested.
"""
from __future__ import annotations
from collections import Counter
from .snd_core import SaveError, require
from .snd_descriptions import effect_info

MAX_PASSIVE = 4
MAX_SERIALIZED_EFFECTS = 48  # format-test ceiling, not a proven game limit
AUTO_IDS = {'0201_IcicleDrop','0203_Makibishi','0210_TrackOption'}
ACTIVE_TO_MODEL = {
    '0001_SwordAction': 'Sword',
    '0002_InstantLateralMove': 'Booster',
    '0004_HomingMissile': 'MissileLauncher',
    '0009_CircualSaw': 'CircualSaw',
    '0011_ReflectiveBeamBarrier': 'ReflectiveBeamBarrier',
}
MIXED_EXPERIMENT = frozenset({'0004_HomingMissile','0011_ReflectiveBeamBarrier'})

def token(tag): return str(tag or '').rsplit('.', 1)[-1]

def skill_kind(spec):
    id_=token(spec.identifier)
    if id_ in ACTIVE_TO_MODEL or effect_info(spec.identifier)[3]=='Active action': return 'Active'
    if token(spec.trigger)=='0901_InConstantBuff': return 'Passive'
    if id_ in AUTO_IDS or id_.startswith('02'): return 'Auto'
    return 'Conditional'

def count_kinds(specs): return Counter(skill_kind(s) for s in specs)

def passive_budget(specs):
    """Both unconditional and conditional STAT buffs consume passive budget."""
    kinds=count_kinds(specs)
    return kinds['Passive']+kinds['Conditional']

def native_action(parser, gear, specs_of, inventory_fn):
    """Return unambiguous same-model action, or None; never infer cross-model."""
    if gear['slot'] != 'Left arm': return None
    action_index=getattr(parser, '_snd_native_action_index', None)
    if action_index is None:
        from collections import defaultdict
        action_index=defaultdict(dict)
        for it in inventory_fn(parser):
            if it['slot']!='Left arm': continue
            for s in specs_of(parser,it['index']):
                if skill_kind(s)=='Active' and ACTIVE_TO_MODEL.get(token(s.identifier))==it['code']:
                    action_index[it['tag']][token(s.identifier)]=s
        parser._snd_native_action_index=action_index
    matching=list(action_index.get(gear['tag'],{}).values())
    found={token(s.identifier):s for s in matching}
    if len(found)>1:raise SaveError('Conflicting native actions found on matching model: '+gear['tag'])
    return next(iter(found.values()),None)

def compatible_action(gear,spec):
    return gear['slot']=='Left arm' and ACTIVE_TO_MODEL.get(token(spec.identifier))==gear['code']

def validate_plan(parser,gear,specs, inventory_fn, specs_of, *, mixed_actions=False,cross_slot_auto=False):
    """Enforced at final export too, not just when a UI button is clicked."""
    require(bool(specs),'Select at least one effect before staging')
    require(len(specs)<=MAX_SERIALIZED_EFFECTS,
        f'Experimental serializer limit is {MAX_SERIALIZED_EFFECTS} effects per item; actual game limit unknown')
    count=count_kinds(specs)
    total_passive=passive_budget(specs)
    require(total_passive<=MAX_PASSIVE,
            f'{gear["code"]}: {total_passive} passive/conditional buff effects selected. v2.7 allows at most {MAX_PASSIVE}.')
    acts=[s for s in specs if skill_kind(s)=='Active']
    if acts:
        require(gear['slot']=='Left arm','Active OT skills are observed only on LEFT-ARM gear. Other slots are blocked.')
        require(len(acts)<=2,'At most two actions in the specifically tested missile + barrier experiment.')
        if len(acts)>1:
            require(mixed_actions,'Two active actions require the explicit Missile + Barrier experiment opt-in.')
            require(frozenset(token(s.identifier) for s in acts)==MIXED_EXPERIMENT and
                    gear['code'] in ('MissileLauncher','ReflectiveBeamBarrier'),
                    'Mixed actions are restricted to Homing Missile + Reflective Beam Barrier on matching left-arm models.')
        else:
            require(compatible_action(gear,acts[0]),
                    'This action is not native to this gear model. Normal edits preserve the same-model active only.')
    for s in specs:
        if skill_kind(s)!='Auto': continue
        # A copied auto + trigger is safest if the exact pair occurs on this gear slot.
        # For left-arm there are no natural 02xx sources in this user save.
        auto_pairs=getattr(parser, '_snd_autopairs_by_slot', None)
        if auto_pairs is None:
            from collections import defaultdict
            auto_pairs=defaultdict(set)
            for it in inventory_fn(parser):
                for v in specs_of(parser,it['index']):
                    if skill_kind(v)=='Auto': auto_pairs[it['slot']].add((v.identifier,v.trigger))
            parser._snd_autopairs_by_slot=auto_pairs
        observed_on_slot=(s.identifier,s.trigger) in auto_pairs[gear['slot']]
        require(observed_on_slot or cross_slot_auto,
                'Auto effect/trigger pair has not been observed on '+gear['slot']+'. Enable the explicit cross-slot experiment to serialize it.')
    return count

def enumerate_auto_templates(parser,gear,inventory_fn,specs_of):
    """One known template per unique auto effect; same-slot source first.
    Trigger can vary by body slot. No new/unobserved tag is constructed.
    """
    choices={}
    for it in inventory_fn(parser):
        for s in specs_of(parser,it['index']):
            if skill_kind(s)!='Auto':continue
            key=token(s.identifier)
            score=(0 if it['slot']==gear['slot'] else 1,0 if it['equipped'] else 1,it['index'])
            if key not in choices or score<choices[key][0]: choices[key]=(score,s,it['slot'])
    return [choices[key][1:] for key in sorted(choices)]

def describe_plan(specs):
    c=count_kinds(specs)
    return (f'{passive_budget(specs)}/{MAX_PASSIVE} passive (incl. {c["Conditional"]} conditional)'
            f'  |  {c["Auto"]} auto  |  {c["Active"]} active  |  {len(specs)} total')
