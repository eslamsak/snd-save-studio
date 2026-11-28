"""Experimental OT gear effect editing for Stupid Never Dies.

Builds an equipment item's EffectSlots from real, already present, tagged
RmoEquipItemEffectSlotInfo records in the user's own save. No speculative IDs,
rare template fabrication, or automatic gameplay-effect claims.
"""
from __future__ import annotations
import struct
from dataclasses import dataclass
from .snd_core import InnerParser, SaveError, require, MAX_FIELDS, MAX_INPUT
from .snd_descriptions import equipment_info, effect_info, condition_info

BASE='Data.GameProgress.PlayerInventory.EquipmentItems'
from .gear_rules_v27 import MAX_SERIALIZED_EFFECTS, validate_plan
MAX_SLOTS=MAX_SERIALIZED_EFFECTS  # serializer-only cap, not gameplay limit

@dataclass(frozen=True)
class EffectSpec:
    identifier: str
    trigger: str
    level: int


def inventory(parser):
    cached = getattr(parser, '_snd_gear_inventory', None)
    if cached is not None: return cached
    root=parser.pathmap.get(BASE)
    require(root is not None and root.type=='ArrayProperty' and root.meta.get('element_type')=='StructProperty','No supported equipment inventory')
    result = [equipment_info(parser,i) for i in range(root.meta['count'])]
    parser._snd_gear_inventory = result
    return result


def get_effect_specs(parser, index):
    cache = parser.__dict__.setdefault('_snd_effect_specs', {})
    if index not in cache:
        info = equipment_info(parser, index)
        cache[index] = tuple(EffectSpec(
            parser.pathmap[f'{BASE}[{index}].EffectSlots[{e["index"]}].EffectId.TagName'].value,
            parser.pathmap[f'{BASE}[{index}].EffectSlots[{e["index"]}].EffectConditionTag.TagName'].value,
            int(e['level'])) for e in info['effects'])
    return list(cache[index])  # copy: staging must never mutate cached source


def observed_effects(parser):
    """Only observed effect/trigger pairs; indexed once per loaded save."""
    cached = getattr(parser, '_snd_observed_effects', None)
    if cached is not None: return cached
    choices={}
    for it in inventory(parser):
        for slot_ix, spec in enumerate(get_effect_specs(parser,it['index'])):
            key=(spec.identifier,spec.trigger)
            if key not in choices:
                choices[key]={'spec':spec,'source_index':it['index'],'source_slot':slot_ix}
    parser._snd_observed_effects=choices
    return choices


def display_effect(spec):
    name=effect_info(spec.identifier)[0]
    trigger=condition_info(spec.trigger)[0]
    return f'{name} — {trigger}'


def _copy_record_with_level(inner,parser,gear_ix,slot_ix,level):
    stem=f'{BASE}[{gear_ix}].EffectSlots[{slot_ix}]'
    element=parser.pathmap.get(stem)
    val=parser.pathmap.get(stem+'.EffectLevel')
    idn=parser.pathmap.get(stem+'.EffectId.TagName')
    cond=parser.pathmap.get(stem+'.EffectConditionTag.TagName')
    require(element is not None and element.type=='StructElement','Not a tagged effect-slot struct')
    require(val is not None and val.type=='IntProperty' and val.size==4 and val.kind=='i','Unexpected effect level serialization')
    require(idn is not None and idn.type=='NameProperty' and cond is not None and cond.type=='NameProperty','Incomplete effect-slot template')
    children=[x for x in parser.nodes if x.path.startswith(stem+'.') and x.name in ('EffectId','EffectConditionTag','EffectLevel') and x.path.count('.')==stem.count('.')+1]
    require({x.name for x in children}=={'EffectId','EffectConditionTag','EffectLevel'},'Unknown effect slot fields')
    require(inner[element.end-9:element.end]==b'\x05\x00\x00\x00None\x00','Effect struct terminator mismatch')
    record=bytearray(inner[element.start:element.end])
    struct.pack_into('<i',record,val.start-element.start,level)
    return bytes(record)


def apply_effect_plans(inner:bytes,parser:InnerParser,plans:dict[int,list[EffectSpec]], permissions=None):
    """Replace complete EffectSlots arrays, adjusting enclosing UE tagged sizes.

    Each candidate effect+condition pair MUST have an exact source record inside
    the same save. Cloned records are structurally identical, with only the
    signed int32 internal level changed. Never touches another item.
    """
    if not plans: return inner
    permissions=permissions or {}
    choices=observed_effects(parser)
    items=inventory(parser)
    patches=[]
    for gear_ix,specs in plans.items():
        require(type(gear_ix)==int and 0<=gear_ix<len(items),'Bad equipment index')
        opts=permissions.get(gear_ix,{})
        validate_plan(parser,items[gear_ix],specs,inventory,get_effect_specs,
                      mixed_actions=bool(opts.get('mixed_actions')),cross_slot_auto=bool(opts.get('cross_slot_auto')))
        require(1<=len(specs)<=MAX_SLOTS,'Experimental editor supports 1–48 serialized effect slots; game support beyond 3 is unverified')
        path=f'{BASE}[{gear_ix}].EffectSlots'
        arr=parser.pathmap.get(path)
        require(arr is not None and arr.type=='ArrayProperty' and arr.meta.get('element_type')=='StructProperty',f'Unsupported slot array for item {gear_ix}')
        records=[]
        for spec in specs:
            require(isinstance(spec,EffectSpec),'Invalid effect specification')
            require(type(spec.level)==int and -1<=spec.level<=100,'Internal effect level must be between -1 and 100')
            choice=choices.get((spec.identifier,spec.trigger))
            require(choice is not None,'Effect/trigger combination does not occur in this save')
            records.append(_copy_record_with_level(inner,parser,choice['source_index'],choice['source_slot'],spec.level))
        new=struct.pack('<i',len(records))+b''.join(records)
        patches.append((arr.start,arr.end,new,path))
    patches.sort(key=lambda x:x[0])
    for a,b in zip(patches,patches[1:]): require(a[1]<=b[0],'Overlapping effect arrays')
    delta_by_size_off={}
    for start,end,data,path in patches:
        delta=len(data)-(end-start)
        if not delta: continue
        ancestors=[n for n in parser.nodes if n.size_off is not None and n.start<=start and n.end>=end]
        require(parser.pathmap[path] in ancestors,'Missing array size field')
        for n in ancestors: delta_by_size_off[n.size_off]=delta_by_size_off.get(n.size_off,0)+delta
    result=bytearray(inner)
    for start,end,data,_ in reversed(patches): result[start:end]=data
    def adjust(off): return off+sum(len(buf)-(en-st) for st,en,buf,_ in patches if en<=off)
    for old_off,delta in delta_by_size_off.items():
        oldsize=struct.unpack_from('<i',inner,old_off)[0]
        require(0<=oldsize+delta<=MAX_INPUT,'UE property length overflow')
        struct.pack_into('<i',result,adjust(old_off),oldsize+delta)
    rewritten=bytes(result)
    check=InnerParser(rewritten)
    require(not check.warnings,'Parser warnings after equipment edit')
    for gear_ix,specs in plans.items():
        readback=get_effect_specs(check,gear_ix)
        require(readback==specs,f'Effect-slot verification failed on equipment {gear_ix}')
    # Guard every *other* saved scalar/ID, and all non-effect fields of edited equipment.
    def exc(path):
        return any(path.startswith(f'{BASE}[{ix}].EffectSlots') for ix in plans)
    for path,node in parser.pathmap.items():
        if exc(path) or path.endswith(']') or not (node.kind or node.value is not None):continue
        newer=check.pathmap.get(path)
        require(newer is not None and newer.value==node.value, 'Unexpected non-effect change at '+path)
    return rewritten


def four_slot_candidates(parser):
    items=inventory(parser)
    result={}
    for slot in ('Head','Left arm','Right arm','Legs'):
        options=[it for it in items if it['slot']==slot]
        options.sort(key=lambda it:(not it['equipped'], not any('DropRate' in e['identifier'] for e in it['effects']),-it['power']))
        result[slot]=options
    return result
