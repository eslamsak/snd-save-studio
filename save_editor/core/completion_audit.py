"""Read-only progress inventory. No fabricated completion percentages or save edits."""
from collections import defaultdict
from datetime import datetime, timezone

PROGRESSION_GROUPS = (
    'StoryProgress', 'DungeonProgress', 'EnemyFirstAppearFinishedFlags',
    'LevelUpReceiptProgress', 'BodyHackPresetProgress', 'JuliaPresentProgress',
    'ZombieSkillShopProgress', 'DavyTaskProgress', 'WishListProgress',
    'PersistentGrowProgress', 'TabletMenuProgress', 'BearCosmeticsProgress',
    'EncyclopediaProgress', 'BgmMenuProgress', 'TipsProgress',
    'EquipmentBadgeProgress', 'CommonMenuProgress',
)

def inspect_progress(nodes):
    """Produce evidence counts; without known denominators no percentage is meaningful.

    Never includes sensitive IDs, account metadata, paths, or raw save contents.
    """
    data={name:dict(fields=0, scalar_fields=0, true_flags=0, false_flags=0,
                    numeric_nonzero=0, numeric_zero=0, collections=0)
          for name in PROGRESSION_GROUPS}
    for node in nodes:
        p=node.path
        if not p.startswith('Data.GameProgress.'):
            continue
        rem=p[len('Data.GameProgress.'):]
        name=rem.split('.',1)[0].split('[',1)[0]
        if name not in data:
            continue
        d=data[name];d['fields']+=1
        if not getattr(node,'editable',False):
            d['collections']+=1
            continue
        d['scalar_fields']+=1
        value=node.value
        if isinstance(value,bool):
            d['true_flags' if value else 'false_flags']+=1
        elif isinstance(value,(int,float)):
            d['numeric_nonzero' if value != 0 else 'numeric_zero']+=1
    return {'version':1,'method':'Observed save fields only; not a completion percentage',
            'completion_verified':False,'sections':data,
            'important_notes':[
              'A nonzero numeric value does not necessarily mean completed.',
              'False flags may represent legitimately unfinished or unvisited content.',
              'The game may store unlocks in arrays, sets and maps not represented by scalar counters.',
              'Story/achievement completion requires independent in-game verification and a full content catalogue.',
              'Account identifiers, raw saved values and personal metadata are excluded.',
            ]}
