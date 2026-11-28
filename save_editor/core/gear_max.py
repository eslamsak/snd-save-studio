"""Mass edit existing effect levels only. No item/skill creation or guessed tags."""
from dataclasses import replace
from .gear_effects_lab import inventory, get_effect_specs, BASE
from .gear_rules_v27 import skill_kind
from .snd_core import require

CAP = 100  # highest observed serialized level, not universal gameplay cap

def target_level(spec):
    # Preserve fixed/unlevelled effects and native actions. Unknown outliers never lowered.
    if skill_kind(spec) == 'Active' or not 0 <= spec.level < CAP:
        return spec.level
    return CAP

def plan_max(parser, indices, changes=None, plans=None):
    changes = changes or {}; plans = plans or {}
    items = inventory(parser)
    updates = {}; structural = {}; counts = dict(items=0, changed=0, fixed=0, already=0, active=0, higher=0)
    for ix in sorted(set(indices)):
        require(type(ix) is int and 0 <= ix < len(items), 'Invalid equipment index')
        specs = plans.get(ix, get_effect_specs(parser,ix))
        result=[]; modified=False
        for j,spec in enumerate(specs):
            slot=j if ix in plans else items[ix]['effects'][j]['index']
            path=f'{BASE}[{ix}].EffectSlots[{slot}].EffectLevel'
            if ix not in plans:
                node=parser.pathmap.get(path)
                require(node is not None and node.editable and node.kind=='i' and node.size==4, 'Unsupported effect field: '+path)
                require(parser.pathmap[path.rsplit('.',1)[0]+'.EffectId.TagName'].value==spec.identifier, 'Effect identity mismatch: '+path)
                spec=replace(spec,level=changes.get(path,spec.level))
            target=target_level(spec)
            if target!=spec.level:
                modified=True; counts['changed']+=1
                if ix not in plans: updates[path]=target
            elif skill_kind(spec)=='Active': counts['active']+=1
            elif spec.level<0: counts['fixed']+=1
            elif spec.level>CAP: counts['higher']+=1
            else: counts['already']+=1
            result.append(replace(spec,level=target))
        if modified:
            counts['items']+=1
            if ix in plans: structural[ix]=result
    return updates,structural,counts
