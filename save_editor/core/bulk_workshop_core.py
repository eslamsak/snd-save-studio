"""Evidence-scoped mass edit planning for user-owned Stupid Never Dies saves.

Only stages existing editable ints and effect-slot templates observed in the loaded save.
No unknown item creation, no speculative hashes, and no unverified gameplay promises.
"""
from __future__ import annotations
from collections import Counter
from dataclasses import asdict
import csv
import json
from pathlib import Path
from .snd_core import SaveError, require
from .gear_effects_lab import EffectSpec, inventory, observed_effects, get_effect_specs, MAX_SLOTS
from .snd_descriptions import effect_info, condition_info
from .gear_rules_v27 import (skill_kind, passive_budget, MAX_PASSIVE, native_action, enumerate_auto_templates, validate_plan)

INV='Data.GameProgress.PlayerInventory.ConsumableItems'
ORGANS='Inventory.Money.Organs.'
DROP='1083_DropRateAdditive_Z'
ACTIVE_NAMES={'0001_SwordAction','0002_InstantLateralMove','0004_HomingMissile','0009_CircualSaw','0011_ReflectiveBeamBarrier'}
ACTIVE_PREFIXES=('0001_','0002_','0004_','0009_','0011_')

def is_active(spec: EffectSpec): return skill_kind(spec)=='Active'
def is_passive(spec: EffectSpec): return skill_kind(spec)=='Passive'
def is_auto(spec: EffectSpec): return skill_kind(spec)=='Auto'
def is_conditional(spec: EffectSpec): return skill_kind(spec)=='Conditional'

def catalog(parser):
    choices=observed_effects(parser)
    frequency=Counter((s.identifier,s.trigger) for i in inventory(parser) for s in get_effect_specs(parser,i['index']))
    rows=[]
    for key, entry in sorted(choices.items(),key=lambda k:(effect_info(k[0][0])[3], effect_info(k[0][0])[0],k[0][1])):
        spec=entry['spec']; label,meaning,caveat,group=effect_info(spec.identifier)
        trigger_text,trigger_desc=condition_info(spec.trigger)
        cat=skill_kind(spec)
        rows.append(dict(category=cat,name=label,effect_id=spec.identifier,trigger=trigger_text,trigger_id=spec.trigger,
                         example_level=spec.level,meaning=meaning,caveat=caveat,trigger_description=trigger_desc,
                         occurrences=frequency[key],source_gear=entry['source_index'],evidence='Observed in loaded save',
                         online_name_verified=False))
    return rows

def inventory_counts(parser, include_presents=False):
    entries=[]
    for bucket in range(3):
        keynode=parser.pathmap.get(f'{INV}[{bucket}].key')
        if keynode is None:continue
        group=str(keynode.value).rsplit('::',1)[-1]
        if group=='Present' and not include_presents:continue
        arr=parser.pathmap.get(f'{INV}[{bucket}].value.ItemCount')
        if arr is None:continue
        for ix in range(arr.meta['count']):
            path=f'{INV}[{bucket}].value.ItemCount[{ix}]'
            tag=parser.pathmap.get(path+'.key.TagName')
            count=parser.pathmap.get(path+'.value')
            if tag is None or count is None or count.kind!='i':continue
            category=('Organs' if tag.value.startswith(ORGANS) else
                     'Materials / currency' if group=='Money' else
                     'Collectibles / unlock items' if group=='Event' else 'Gifts')
            entries.append(dict(path=count.path,tag=tag.value,value=count.value,group=group,category=category))
    return entries

def planned_inventory_changes(parser, current_changes, amount, scope):
    require(type(amount)==int and 0<=amount<=999999, 'Select a quantity between 0 and 999,999')
    require(scope in ('Organs','Materials / currency','All stackable items'), 'Unknown inventory scope')
    result={}
    for x in inventory_counts(parser):
        if scope=='Organs' and x['category']!='Organs':continue
        if scope=='Materials / currency' and x['category']!='Materials / currency':continue
        if scope=='All stackable items' and x['category']=='Collectibles / unlock items':continue
        if x['value']!=amount:result[x['path']]=amount
    return result

def _native_active(parser,gear):
    """Preserves only game-native model action, even after earlier malformed edits."""
    action=native_action(parser,gear,get_effect_specs,inventory)
    if action is not None:return [action]
    if gear['slot']=='Left arm':
        raise SaveError(f'Native left-arm action could not be verified for {gear["tag"]}.')
    return []


def build_gear_plans(parser,indices,drop_copies=3,level=100,
                     include_all_passives=False, include_auto=False,
                     include_conditional=False):
    """v2.7: 4 MAX passive effects, auto skills outside passive budget.

    Four drop copies leave no spare passive slots.  If selected, other passives
    fill the remaining positions up to 4; never silently create five passives.
    """
    require(type(level)==int and 0<=level<=100,'Internal skill level must be 0–100')
    require(type(drop_copies)==int and 0<=drop_copies<=MAX_PASSIVE,
            'Drop-rate copies must be between 0 and 4')
    items=inventory(parser);sources=observed_effects(parser)
    lookup={key:v['spec'] for key,v in sources.items()}
    drop=next((s for s in lookup.values() if DROP in s.identifier and is_passive(s)),None)
    require(drop is not None or not drop_copies,'Your save has no constant Item Drop Rate template')
    others=sorted((s for s in lookup.values() if is_passive(s) and DROP not in s.identifier),key=lambda s:s.identifier)
    conditional=sorted((s for s in lookup.values() if is_conditional(s)),key=lambda s:(s.identifier,s.trigger))
    require(indices and len(set(indices))==len(indices),'Select one or more unique pieces')
    plans={}
    for ix in indices:
        require(type(ix)==int and 0<=ix<len(items),'Invalid gear index')
        gear=items[ix]
        native=_native_active(parser,gear)
        specs=native[:]
        if drop:
            specs += [EffectSpec(drop.identifier,drop.trigger,level) for _ in range(drop_copies)]
        if include_all_passives:
            for s in others[:MAX_PASSIVE-drop_copies]:
                specs.append(EffectSpec(s.identifier,s.trigger,level))
        if include_auto:
            specs.extend(EffectSpec(s.identifier,s.trigger,level)
                         for s,source_slot in enumerate_auto_templates(parser,gear,inventory,get_effect_specs)
                         if source_slot==gear['slot'])
        if include_conditional:
            # Unsafe to propagate arbitrary conditional triggers across slots.
            compatible={(s.identifier,s.trigger) for i in items if i['slot']==gear['slot']
                        for s in get_effect_specs(parser,i['index']) if is_conditional(s)}
            for s in conditional:
                if (s.identifier,s.trigger) in compatible and passive_budget(specs)<MAX_PASSIVE:
                    specs.append(EffectSpec(s.identifier,s.trigger,level))
        # Never add a cross-model or second active inadvertently.
        validate_plan(parser,gear,specs,inventory,get_effect_specs)
        plans[ix]=specs
    return plans

def export_catalog(parser, target:Path):
    records=catalog(parser)
    if target.suffix.lower()=='.json':
        target.write_text(json.dumps(dict(metadata=dict(description='Observed effects in a single save; not a complete official game database',
                        records=len(records),verified_gameplay=False),effects=records),indent=2),encoding='utf-8')
    else:
        with target.open('w',newline='',encoding='utf-8-sig') as f:
            w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
    return len(records)

def named_receipts(parser):
    """Known Zombie receipt names, not their live activation state."""
    root=parser.pathmap.get('Data.GameProgress.ZombieSkillShopProgress.LookReceiptSet')
    if root is None:return []
    return [parser.pathmap[f'{root.path}[{i}].TagName'].value for i in range(root.meta['count'])
            if f'{root.path}[{i}].TagName' in parser.pathmap]

def named_style_progress(parser):
    root=parser.pathmap.get('Data.GameProgress.PlayerGrow.CoreSkillGrowData')
    if root is None:return []
    result=[]
    for i in range(root.meta['count']):
        stem=f'{root.path}[{i}]'
        tag=parser.pathmap.get(stem+'.EnemyTribeTag.TagName')
        exp=parser.pathmap.get(stem+'.TotalExp')
        if tag:result.append(dict(enemy_tag=tag.value,total_exp=exp.value if exp else None))
    return result

def humanize_token(token):
    import re
    return re.sub(r'(?<=[a-z])(?=[A-Z])',' ',token).replace('_',' ')

def all_skill_records(parser):
    all_records=[]
    for row in catalog(parser):
        all_records.append(dict(system='OT Body Hack',kind=row['category'],name=row['name'],tag=row['effect_id'],
                                trigger=row['trigger'],observed_count=row['occurrences'],
                                certainty='Verified exact identifier in save / function inferred from name'))
    for tag in named_receipts(parser):
        all_records.append(dict(system='Bessie Burger',kind='Zombie receipt / shop record',
                          name=humanize_token(tag.rsplit('.',1)[-1]),tag=tag,trigger='Not an equipped OT skill',
                          observed_count=1,certainty='Verified receipt tag; current combat activation not established'))
    for row in named_style_progress(parser):
        tag=row['enemy_tag'];name=humanize_token(tag.split('.')[2]) if len(tag.split('.'))>2 else tag
        all_records.append(dict(system='Style / core progression',kind='Style progress — NOT a skill ID',name=name,
                           tag=tag,trigger=f'Total EXP: {row["total_exp"]}',observed_count=1,
                           certainty='Verified enemy/style progression; does not identify randomized Style skill'))
    return all_records

def export_all_skill_records(parser,target:Path):
    rows=all_skill_records(parser)
    if target.suffix.lower()=='.json':
        target.write_text(json.dumps(dict(disclaimer='Observed records, not full official skill names/effects or unlock guarantees',
                        records=rows),ensure_ascii=False,indent=2),encoding='utf-8')
    else:
        with target.open('w',newline='',encoding='utf-8-sig') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    return len(rows)
