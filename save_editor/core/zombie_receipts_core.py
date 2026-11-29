"""Read and experimentally filter the *purchased* Zombie Level-Up Receipt set.

Important: purchased receipt records are NOT proven to be the random offer pool.
This is NOT a working Legendary-only runtime mod. Export separate test copies only.
"""
from __future__ import annotations
import csv
from bisect import bisect_left
from collections import Counter
from pathlib import Path
import re
import struct
from .snd_core import InnerParser, SaveError, require

PURCHASED = 'Data.GameProgress.LevelUpReceiptProgress.PurchasedReceiptSet'
SEEN = 'Data.GameProgress.ZombieSkillShopProgress.LookReceiptSet'
RANKS = ('Common', 'Uncommon', 'Rare', 'Epic', 'Legendary')
RANKVAL = {r:i for i,r in enumerate(RANKS)}
PREFIX = 'LevelUpReceipt.Receipt.'


def split_tier(tag: str):
    """Only interpret observed .Common/.Uncommon/... suffixes as tiers."""
    if not tag.startswith(PREFIX): return None
    remainder = tag[len(PREFIX):]
    parts = remainder.rsplit('.', 1)
    if len(parts) != 2 or parts[1] not in RANKVAL: return None
    return parts[0], parts[1]


def purchased_receipts(parser: InnerParser):
    n=parser.pathmap.get(PURCHASED)
    require(n is not None and n.type=='SetProperty', 'Purchased Zombie receipt set not found. Use SlotData00.sav')
    result=[]
    keys=sorted(parser.pathmap)
    for ix in range(n.meta['count']):
        entry=parser.pathmap.get(f'{PURCHASED}[{ix}]')
        tag_node=parser.pathmap.get(f'{PURCHASED}[{ix}].TagName')
        require(entry and tag_node and entry.type=='StructProperty' and tag_node.type=='NameProperty',
                'Unexpected purchased receipt entry structure')
        split=split_tier(tag_node.value)
        require(split is not None, 'Unknown purchased receipt name or tier: '+str(tag_node.value))
        # Restrict to expected simple GameplayTag record; don't delete opaque fields.
        prefix=entry.path+'.'
        start=bisect_left(keys,prefix);end=bisect_left(keys,prefix+'\U0010ffff')
        children=[parser.pathmap[k] for k in keys[start:end] if k.startswith(prefix)]
        require(len(children)==1 and children[0] is tag_node, 'Purchased entry has extra fields; abort')
        result.append({'index':ix,'skill':split[0],'tier':split[1], 'tag':tag_node.value,
                       'start':entry.start,'end':entry.end})
    require(len({x['tag'] for x in result})==len(result),'Duplicate purchased receipt tags')
    return result


def seen_receipts(parser:InnerParser):
    n=parser.pathmap.get(SEEN)
    if not n:return []
    result=[]
    for i in range(n.meta['count']):
        t=parser.pathmap.get(f'{SEEN}[{i}].TagName')
        if t and isinstance(t.value,str):result.append(t.value)
    return result


def summary(parser:InnerParser):
    entries=purchased_receipts(parser)
    tiers=Counter(x['tier'] for x in entries)
    highest=next((x for x in reversed(RANKS) if tiers[x]),None)
    families={}
    for x in entries:
        fam=families.setdefault(x['skill'],[])
        fam.append(x['tier'])
    return {'purchased_count':len(entries),'known_shop_count':len(seen_receipts(parser)),
            'tiers':{tier:tiers[tier] for tier in RANKS},'highest_purchased':highest,
            'families':len(families), 'legendary_purchased':tiers['Legendary']}


def keep_entries(entries:list[dict], mode:str):
    if mode=='global_highest':
        maximum=max(RANKVAL[x['tier']] for x in entries)
        return [x for x in entries if RANKVAL[x['tier']]==maximum]
    if mode=='per_skill_highest':
        max_by_skill={}
        for x in entries:
            max_by_skill[x['skill']]=max(max_by_skill.get(x['skill'],-1),RANKVAL[x['tier']])
        return [x for x in entries if RANKVAL[x['tier']]==max_by_skill[x['skill']]]
    if mode=='legendary_only':
        available=[x for x in entries if x['tier']=='Legendary']
        require(bool(available),'No Legendary purchased receipt is present. Refusing to empty the set.')
        return available
    raise SaveError('Unrecognised receipt filter mode')


def experimental_filter_purchased(inner:bytes,parser:InnerParser,mode:str):
    """Return new plaintext, filter report. Removes only *purchased records*, not offer candidates.

    This is a research experiment, not confirmed gameplay behaviour. Every byte other than
    the collection payload, its count, and enclosing tagged property sizes stays unchanged.
    """
    entries=purchased_receipts(parser)
    require(bool(entries),'Purchased Zombie receipt set is empty; refuse empty output')
    kept=keep_entries(entries,mode)
    require(bool(kept) and len(kept)<=len(entries),'Invalid filter: no receipts would remain')
    target=parser.pathmap[PURCHASED]
    removed,n=struct.unpack_from('<ii',inner,target.start)
    require(removed==0 and n==len(entries),'Unexpected SetProperty header')
    require(entries[0]['start']==target.start+8,'First receipt record does not begin after set header')
    for left,right in zip(entries,entries[1:]):
        require(left['end']==right['start'],'Discontinuous receipt entry data')
    require(entries[-1]['end']==target.end,'Purchased receipt array has unexplained trailing bytes')
    content=b''.join(inner[e['start']:e['end']] for e in kept)
    newpayload=struct.pack('<ii',0,len(kept))+content
    oldpayload=inner[target.start:target.end]
    delta=len(newpayload)-len(oldpayload)
    buf=bytearray(inner[:target.start]+newpayload+inner[target.end:])
    covers=[x for x in parser.nodes if x.size_off is not None and x.start<=target.start and x.end>=target.end]
    require(target in covers,'Set property size tag missing')
    for field in covers:
        oldsz=struct.unpack_from('<i',inner,field.size_off)[0]
        require(0<=oldsz+delta<=len(buf),'Bad resized parent')
        # All enclosing property size offsets are before the edited payload.
        require(field.size_off<target.start,'Unsafe parent size offset after payload')
        struct.pack_into('<i',buf,field.size_off,oldsz+delta)
    modified=bytes(buf)
    check=InnerParser(modified)
    updated=purchased_receipts(check)
    require([e['tag'] for e in updated]==[e['tag'] for e in kept], 'Receipt list changed unexpectedly')
    # Every other parsed field (including other inventory, story, core & equipment) is unchanged.
    for before in parser.nodes:
        if before.path.startswith(PURCHASED+'['):continue
        after=check.pathmap.get(before.path)
        require(after is not None and after.type==before.type and after.value==before.value,
                'A non-receipt save field changed unexpectedly: '+before.path)
    return modified, {'mode':mode,'before':len(entries),'after':len(kept),
                      'removed':[e['tag'] for e in entries if e not in kept],
                      'retained':[e['tag'] for e in kept],
                      'warning':'PurchasedReceiptSet may not be the runtime level-up candidate pool. This edit does NOT guarantee Epic or Legendary choices.'}


def export_csv(path:Path,parser:InnerParser):
    entries=purchased_receipts(parser)
    shop=set(seen_receipts(parser))
    family_tiers={}
    for e in entries:
        family_tiers[e['skill']]=max(RANKVAL[e['tier']],family_tiers.get(e['skill'],-1))
    with path.open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=('skill','tier','is_highest_owned_for_skill','receipt_id'))
        writer.writeheader()
        for e in entries:
            writer.writerow({'skill':e['skill'],'tier':e['tier'],
                 'is_highest_owned_for_skill':RANKVAL[e['tier']]==family_tiers[e['skill']],
                 'receipt_id':e['tag']})
    return len(entries)
