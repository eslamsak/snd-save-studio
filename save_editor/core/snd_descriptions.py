"""Human-readable labels for Stupid Never Dies save effects.

Confirmed = literal identifiers in the user's save or visible in-game UI.
Inferred = conservative interpretation of identifier names; not measured gameplay.
The numerical magnitude/stacking formulas are unknown.
This module never changes save data.
"""
import re

EFFECTS = {
    '1083_DropRateAdditive_Z': ('Item drop rate', 'May increase the chance of receiving an item when a drop is rolled.', 'In your earlier test, Amethyst O-0008 displayed “Item Drop Rate +30” even after its saved effect level changed from 8 to 100. Actual probabilities and caps are NOT established.', 'Loot'),
    '1081_CriticalAddDmgBuff_Z': ('Critical-hit damage', 'May increase the DAMAGE of attacks that already land a critical hit.', 'Not the same as critical-hit chance. The amount and formula are not established.', 'Damage'),
    '1084_MaxHPUpBuff_Z': ('Maximum health', 'May increase your maximum HP while the bonus is active.', 'The exact HP increase and whether it updates immediately are not established.', 'Survival'),
    '0802_CriticalRateUp': ('Critical-hit chance', 'May make your attacks score critical hits more often.', 'A higher critical chance is different from stronger critical damage. No exact percentage is known.', 'Damage'),
    '0004_HomingMissile': ('Homing missile', 'Provides a homing-missile combat action.', 'This is an active ability, not an automatic item-drop bonus.', 'Active action'),
    '0001_SwordAction': ('Sword attack', 'Provides a sword-based combat action.', 'This is an active ability, not a passive combat stat.', 'Active action'),
    '0201_IcicleDrop': ('Icicle drop', 'An automatic ice-related effect with a saved activation trigger.', 'The file indicates a trigger when the PLAYER receives a status effect; confirm exact behaviour in-game.', 'Automatic skill'),
    '0808_CrazyDashDamageReduction': ('Crazy Dash protection', 'Appears to reduce incoming damage while performing Crazy Dash.', 'The exact damage reduction and timing are not proven.', 'Survival'),
    '1080_BiteGaugeHeal_Z': ('Bite-gauge recovery', 'May restore or improve a Bite-related resource.', 'The internal name is ambiguous: whether it restores health, gauge or both needs an in-game check.', 'Resource'),
    '1085_DamageCutBuffPL_Z': ('Damage reduction', 'May reduce incoming damage while its condition is active.', 'No confirmed reduction percentage or damage type.', 'Survival'),
    '0011_ReflectiveBeamBarrier': ('Reflective beam barrier', 'An active defensive OT action involving a beam-reflecting barrier.', 'Exact damage, duration and deflection behaviour need verification inside the game.', 'Active action'),
    '0009_CircualSaw': ('Circular saw', 'An OT active attack that uses a circular saw.', 'Its exact damage and cooldown remain unmeasured.', 'Active action'),
    '1079_BiteGaugeHeal_C3': ('Conditional Bite-gauge recovery', 'Appears to restore or affect the Bite gauge when its specified trigger happens.', 'Despite the word Heal, the exact resource changed and effect amount are not yet confirmed in-game.', 'Resource'),
    '0810_AttackUp_always': ('Attack boost', 'May increase attack power while its saved condition is satisfied.', 'Despite the internal name saying always, these items have specific low-HP or daytime conditions; do not assume the effect works constantly.', 'Damage'),
    '0002_InstantLateralMove': ('Quick sideways move', 'Provides an instant sideways movement action.', 'An active movement ability, not a passive speed percentage.', 'Active action'),
    '0811_CriticalRateUp_always': ('Critical-hit chance increase', 'May increase critical-hit rate while its condition is met.', 'Despite _always in the ID, the actual record has specific conditions such as nighttime, no-bite, or mission state. No % verified.', 'Damage'),
    '0804_HpRecoveryRate': ('HP recovery on trigger', 'May recover health when the associated event happens.', 'The recovered amount and any cooldown are unknown.', 'Healing'),
    '1076_HpRecoveryRate_C3': ('Conditional HP recovery', 'May recover HP following the saved condition.', 'Exact magnitude and stack behavior are unverified.', 'Healing'),
    '0203_Makibishi': ('Makibishi trap', 'A conditional effect labeled Makibishi in the game data.', 'Whether it summons a damaging trap and its timing must be confirmed in-game.', 'Automatic skill'),
    '0210_TrackOption': ('Tracking option', 'A condition-triggered option/effect with a tracking-like internal name.', 'What is tracked, and whether it is offensive, is not yet verified.', 'Automatic skill'),
}

CONDITIONS = {
    '0901_InConstantBuff': ('While equipped', 'A constant-buff condition; expected to remain active while the relevant item is equipped.'),
    '0706_OnPlayerStatusEffectApplied': ('When you receive a status effect', 'Game ID indicates activation when a status effect is applied to the PLAYER.'),
    '0304_InInstantSkillAttack': ('During an Instant Skill attack', 'Only expected to work when the saved Instant Skill attack condition is met.'),
    '0902_InCrazyDash': ('During Crazy Dash', 'Only expected to work while using Crazy Dash.'),
    '0303_InOTActiveSkillAttack': ('While using an OT active skill', 'Expected to apply to attacks classified as OT active skills.'),
    '0403_OnStyleSkillActivated': ('After using a Style Skill', 'The effect is linked to Style Skill activation.'),
    '0702_OnCrazyDashCounterRepelSuccessful': ('After a successful Crazy Dash counter', 'Triggered by a successful counter or repel associated with Crazy Dash.'),
    '0701_OnLevelUp': ('When you level up', 'Triggered by the level-up event, not necessarily a permanent buff.'),
    '0113_InHitPointLess': ('When health is low', 'Applies only while the saved low-health condition is satisfied; threshold is unknown.'),
    '0601_InStageNoon': ('During daytime stage', 'Requires the game stage to meet its daylight/noon condition.'),
    '0105_InCannotBite': ('When Bite is unavailable', 'Condition indicates Bite cannot be used.'),
    '0107_InAnnihilationMission': ('During annihilation mission', 'Mission-type condition; not always active.'),
    '0101_InFullHp': ('At full HP', 'Requires full health.'),
    '0602_InStageNight': ('During nighttime stage', 'Requires game stage night flag.'),
    '0727_OnGetInstantSkills': ('When obtaining an Instant Skill', 'Event-based activation after obtaining an Instant Skill.'),
    '0703_OnDefeatEnemy': ('After defeating an enemy', 'Event-based activation after a kill.'),
    '0708_OnEnemyStatusEffectApplied': ('When enemy receives a status effect', 'Requires an enemy status effect to be applied.'),
    '0710_OnPlayerDown': ('When player goes down', 'Player-down event; whether auto-revive occurs is not verified.'),
    'None': ('Action / no saved trigger', 'There is no saved trigger tag; the action may be manually activated.'),
}

RARITY = {'Common':'Common • 1 star','Uncommon':'Uncommon • 2 stars','Rare':'Rare • 3 stars','Epic':'Epic • 4 stars','Legendary':'Legendary • 5 stars'}


def effect_info(tag):
    """Return display name, gameplay meaning, caveat and group."""
    tag = str(tag or 'None')
    token = tag.rsplit('.', 1)[-1]
    if token in EFFECTS:
        return EFFECTS[token]
    readable = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', token)
    readable = re.sub(r'^\d+_', '', readable).replace('_Z','').replace('_',' ').strip()
    return (readable or 'Unknown effect', 'This effect is recorded on the item, but its function has not yet been identified.', 'Inspect the item’s description in the game before changing values.', 'Unknown')


def condition_info(tag):
    token = str(tag or 'None').rsplit('.', 1)[-1]
    return CONDITIONS.get(token, ('Unknown activation condition', 'The game-specific activation rule is not verified.'))


def equipment_info(parser, index):
    # v2.8: decoded saves are immutable until export; index each item just once.
    cache = parser.__dict__.setdefault('_snd_equipment_info', {})
    if index in cache:
        return cache[index]
    base = f'Data.GameProgress.PlayerInventory.EquipmentItems[{index}]'
    def get(path, default=None):
        n = parser.pathmap.get(base + '.' + path)
        return n.value if n is not None else default
    item_tag = get('ID.TagName', 'Unknown equipment')
    chunk = str(item_tag).split('.')
    slot = {'Leg':'Legs','Head':'Head','ArmLeft':'Left arm','ArmRight':'Right arm'}.get(chunk[-2] if len(chunk)>1 else '', chunk[-2] if len(chunk)>1 else 'Gear')
    code = chunk[-1]
    item_name = 'Amethyst O-0008' if slot=='Legs' and code=='Data13' else (code if not code.startswith('Data') else f'{slot} gear {code}')
    raw_rarity = str(get('Rarity','Unknown')).rsplit('::',1)[-1]
    effects=[]
    array=parser.pathmap.get(base+'.EffectSlots')
    indices=range(array.meta.get('count',0)) if array is not None else ()
    for i in sorted(indices):
        ef=get(f'EffectSlots[{i}].EffectId.TagName')
        if not ef: continue
        trigger=get(f'EffectSlots[{i}].EffectConditionTag.TagName','None')
        lvl=get(f'EffectSlots[{i}].EffectLevel')
        name, meaning, caveat, group=effect_info(ef)
        ctitle,cdesc=condition_info(trigger)
        effects.append(dict(index=i, identifier=ef, name=name, description=meaning, caveat=caveat, group=group, trigger=ctitle, trigger_description=cdesc, level=lvl))
    info = dict(index=index, base=base, tag=item_tag, name=item_name, code=code, slot=slot,
                rarity=raw_rarity, rarity_label=RARITY.get(raw_rarity,raw_rarity), power=get('Score'), equipped=get('bPlayerEquip') is True,
                layer=get('DropLayer'), effects=effects)
    cache[index] = info
    return info


def equipment_for_path(parser, path):
    match=re.search(r'Data\.GameProgress\.PlayerInventory\.EquipmentItems\[(\d+)\]', path)
    return equipment_info(parser,int(match.group(1))) if match else None


def equipment_field_description(parser, node):
    info=equipment_for_path(parser,node.path)
    if not info: return None
    p=node.path
    title=f'[{info["index"]+1}] {info["name"]}'
    effect_match=re.search(r'EffectSlots\[(\d+)\]',p)
    if effect_match:
        ix=int(effect_match.group(1))
        eff=next((e for e in info['effects'] if e['index']==ix),None)
        if eff:
            if node.name=='EffectLevel':
                label=f'{title} — {eff["name"]} (internal level)'
                note=(f'WHAT IT DOES: {eff["description"]}\nWHEN: {eff["trigger"]}. '
                      f'IMPORTANT: This saved level ({node.value}) is NOT a percentage or a skill-slot count. {eff["caveat"]}')
                return 'Equipment effects',label,note
            if node.name=='TagName':
                return 'Equipment effects',f'{title} — {eff["name"]} (game identifier)',f'Saved effect ID: {node.value}. Editing this may replace a skill, not add another. {eff["caveat"]}'
    if node.name=='Score':
        return 'Equipment properties', f'{title} — Power (PWR)', 'The power number displayed on the equipment card. It is not a drop-rate percentage or a rarity chance.'
    if node.name=='DropLayer':
        return 'Equipment properties', f'{title} — Recorded drop layer', 'The saved layer number associated with this item. It does NOT control how often chests or loot appear.'
    if node.name=='bPlayerEquip':
        return 'Equipment properties', f'{title} — Equipped', 'Yes means this piece is marked as equipped. Multiple slots/presets may have separate state; check the actual loadout in-game.'
    if node.name=='Rarity':
        return 'Equipment properties', f'{title} — Rarity', 'The saved rarity category (Common, Uncommon, Rare, etc.). Changing this label alone may not change the item’s skills or power.'
    if node.name=='TagName':
        return 'Equipment properties',f'{title} — Equipment ID', 'Identifies the equipment model. Changing this may replace the item; use Advanced tools only.'
    return 'Equipment properties',f'{title} — {node.name}', 'An internal equipment value. Its impact on gameplay has not been verified.'
