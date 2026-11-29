"""Append known records to a private working copy. No guessed IDs or donor account fields."""
from __future__ import annotations
import csv, json, re, struct
from pathlib import Path
from functools import lru_cache
from .snd_core import InnerParser, require, encode_fstr, MAX_FIELDS, MAX_INPUT
from .reference_import import money_records, ORGANS
from .zombie_receipts_core import PURCHASED, split_tier, purchased_receipts
from .gear_effects_lab import BASE, inventory, get_effect_specs, _copy_record_with_level, EffectSpec
from .gear_rules_v27 import skill_kind, compatible_action
from .snd_descriptions import effect_info

DATA = Path(__file__).resolve().parents[1]/'data'
RARITIES = ('Common','Uncommon','Rare','Epic','Legendary')
@lru_cache(maxsize=1)
def known_catalog():
    return json.loads((DATA/'known_unlock_catalog.json').read_text(encoding='utf-8'))

END = b'\x05\x00\x00\x00None\x00'
FIELDS = {'ID','Rarity','EffectSlots','DropLayer','bPlayerEquip','PresetNumbers','Score','StateFlags'}

def append_records(p, n, records, count_offset):
    require(not p.warnings and not n.note and n.size_off is not None,'Unsupported collection')
    require(records and n.meta['count']+len(records)<=MAX_FIELDS,'Collection count limit')
    blob=b''.join(records); require(len(p.b)+len(blob)<MAX_INPUT,'Save size limit')
    out=bytearray(p.b[:n.end]+blob+p.b[n.end:])
    struct.pack_into('<i',out,n.start+count_offset,n.meta['count']+len(records))
    parents=[x for x in p.nodes if x.size_off is not None and x.start<=n.start and x.end>=n.end]
    require(n in parents,'Missing collection size')
    for x in parents:
        old=struct.unpack_from('<i',p.b,x.size_off)[0]
        require(x.size_off<n.start and 0<=old+len(blob)<MAX_INPUT,'Invalid enclosing property')
        struct.pack_into('<i',out,x.size_off,old+len(blob))
    q=InnerParser(bytes(out));require(not q.warnings,'Parser warnings after append')
    require(q.pathmap[n.path].meta['count']==n.meta['count']+len(records),'Count mismatch')
    for x in p.nodes:
        y=q.pathmap.get(x.path)
        require(y is not None and y.type==x.type and (not x.kind or y.value==x.value),'Existing field changed: '+x.path)
    return q

def tag_encoder(p, entry, tag_node):
    require(tag_node.type=='NameProperty' and tag_node.encoding in ('ansi','utf16') and tag_node.size_off is not None,'Unexpected tag format')
    require(p.b[entry.end-9:entry.end]==END and entry.start<=tag_node.size_off<tag_node.start,'Invalid tag template')
    children=[x for x in p.nodes if x.path.startswith(entry.path+'.')]
    require(children==[tag_node],'Unexpected extra tag fields')
    left=p.b[entry.start:tag_node.start];right=p.b[tag_node.end:entry.end];offset=tag_node.size_off-entry.start
    def encode(text):
        encoded=encode_fstr(text,tag_node.encoding);rec=bytearray(left+encoded+right)
        struct.pack_into('<i',rec,offset,len(encoded));return bytes(rec)
    return encode

def organ_catalog(p, reference=None):
    with (DATA/'inventory_database_observed_v2.4.csv').open(encoding='utf-8-sig',newline='') as f:
        ids={r['tag'] for r in csv.DictReader(f)} | set(known_catalog()['organs'])
    if reference is not None:
        require(p.header['class']==reference.header['class'],'Reference save class mismatch')
        _,rr=money_records(reference);ids.update(rr)
    _,existing=money_records(p)
    return sorted(t for t in ids if ORGANS.fullmatch(t) and len(t)<=180 and t not in existing)

def add_known_organs(p,tags,quantity=100,reference=None):
    tags=list(tags); require(type(quantity)is int and 1<=quantity<=9999,'Quantity: 1–9999')
    require(0<len(tags)<=250 and len(tags)==len(set(tags)) and set(tags)<=set(organ_catalog(p,reference)),'Select known missing organ IDs')
    n,old=money_records(p); candidates=[v for k,v in old.items() if ORGANS.fullmatch(k)]
    require(candidates,'No compatible organ record template in target')
    k,t,_=candidates[0]
    encode=tag_encoder(p,k,t)
    q=append_records(p,n,[encode(tag)+struct.pack('<i',quantity) for tag in tags],4)
    _,after=money_records(q)
    require(set(after)==set(old)|set(tags) and all(after[tag][2].value==quantity for tag in tags),'Organ verification failed')
    return q

def receipt_catalog(p,reference=None):
    with (DATA/'reference_20261103'/'zombie_receipt_identifiers.csv').open(encoding='utf-8-sig',newline='') as f:
        ids={r['receipt_id'] for r in csv.DictReader(f) if r['record_class']=='purchased_tier_receipt'} | set(known_catalog()['purchased_receipts'])
    if reference is not None:
        require(p.header['class']==reference.header['class'],'Reference save class mismatch')
        ids.update(r['tag'] for r in purchased_receipts(reference))
    existing={r['tag'] for r in purchased_receipts(p)}
    return sorted(t for t in ids-existing if split_tier(t) and len(t)<=180 and re.fullmatch(r'[A-Za-z0-9_.]+',t))

def add_known_receipts(p,tags,reference=None):
    tags=list(tags);require(0<len(tags)<=500 and len(tags)==len(set(tags)) and set(tags)<=set(receipt_catalog(p,reference)),'Select known missing purchased receipts')
    n=p.pathmap[PURCHASED];old=purchased_receipts(p)
    require(struct.unpack_from('<i',p.b,n.start)[0]==0,'Unsupported purchased receipt removal records')
    src=p if old else reference
    require(src is not None and src.pathmap[PURCHASED].meta['params']==n.meta['params'] and src.pathmap[PURCHASED].meta['count']>0,'No compatible purchased receipt template; load a reference')
    entry=src.pathmap[PURCHASED+'[0]'];t=src.pathmap[entry.path+'.TagName']
    encode=tag_encoder(src,entry,t)
    q=append_records(p,n,[encode(tag) for tag in tags],4)
    require({r['tag'] for r in purchased_receipts(q)}=={r['tag'] for r in old}|set(tags),'Receipt verification failed')
    return q

def gear_templates(p,reference=None):
    """Only full, observed, unequipped templates with empty preset links; prefer own save."""
    result={};target=p.pathmap.get(BASE)
    require(target is not None and target.type=='ArrayProperty','No equipment collection')
    for src in (p,reference):
        if src is None:continue
        require(p.header['class']==src.header['class'],'Reference save class mismatch')
        root=src.pathmap.get(BASE)
        require(root is not None and root.meta['params']==target.meta['params'],'Equipment schema mismatch')
        direct_fields={}
        pattern=re.compile(re.escape(BASE)+r'\[(\d+)\]\.([^.[\]]+)')
        for node in src.nodes:
            match=pattern.fullmatch(node.path)
            if match:direct_fields.setdefault(int(match[1]),set()).add(match[2])
        for it in inventory(src):
            stem=it['base']; entry=src.pathmap[stem]
            direct=direct_fields.get(it['index'],set())
            if direct!=FIELDS or entry.type!='StructElement' or it['rarity'] not in RARITIES or it['equipped'] or src.pathmap[stem+'.PresetNumbers'].meta.get('count')!=0 or src.pathmap[stem+'.StateFlags'].value not in (4,6):continue
            if src.b[entry.end-9:entry.end]!=END:continue
            result.setdefault((it['slot'],it['rarity'],it['tag']),(src,it))
    return result

def gear_choices(p,reference,template):
    """Known pairs only; native active and same-slot autos; distinct IDs recommended."""
    _,it=template;options={}
    for src in (p,reference):
        if src is None:continue
        for gear in inventory(src):
            for ix,s in enumerate(get_effect_specs(src,gear['index'])):
                kind=skill_kind(s)
                if kind=='Active' and not compatible_action(it,s):continue
                if kind=='Auto' and gear['slot']!=it['slot']:continue
                if kind=='Conditional':continue
                options.setdefault((s.identifier,s.trigger),(src,gear['index'],ix,s))
    return options

def recommended(options,mode):
    passive=[];actions=[];seen=set()
    def sortkey(entry):
        s=entry[1][3]; label=effect_info(s.identifier)[0].lower()
        rank=next((i for i,w in enumerate(('attack','damage','critical','recovery','health','drop')) if w in label),6)
        return effect_info(s.identifier)[3]=='Unknown',rank,label,s.identifier
    for key,(_,_,_,s) in sorted(options.items(),key=sortkey):
        if s.identifier in seen:continue
        seen.add(s.identifier)
        if skill_kind(s)=='Passive':passive.append(key)
        elif skill_kind(s)==mode:actions.append(key)
    if mode=='Passive':return passive[:4] if len(passive)>=4 else []
    return passive[:3]+actions[:1] if len(passive)>=3 and actions else []

def create_gear(p,reference,template_key,pairs,level=100):
    require(type(level)is int and 1<=level<=100,'Effect level: 1–100 (observed range)')
    templates=gear_templates(p,reference);require(template_key in templates,'Select an observed equipment template')
    src,it=templates[template_key];options=gear_choices(p,reference,(src,it));pairs=list(pairs)
    require(len(pairs)==4 and len({k[0] for k in pairs})==4 and all(k in options for k in pairs),'Choose four distinct observed effects')
    kinds=[skill_kind(options[k][3]) for k in pairs];require(kinds.count('Passive') in (3,4) and sum(k in ('Auto','Active') for k in kinds)<=1,'Use four passives or three passives plus one native action/auto')
    # Rebuild ONLY effect array of a full collected template. All eight fields retained; no preset or equip linkage.
    entry=src.pathmap[it['base']];arr=src.pathmap[it['base']+'.EffectSlots'];require(arr.type=='ArrayProperty' and arr.meta.get('element_type')=='StructProperty' and arr.size_off is not None,'Unsupported effects array')
    records=[];expected=[]
    for k in pairs:
        donor,gi,si,s=options[k];lv=s.level if s.level<0 else level
        records.append(_copy_record_with_level(donor.b,donor,gi,si,lv));expected.append(EffectSpec(s.identifier,s.trigger,lv))
    content=struct.pack('<i',len(records))+b''.join(records)
    rec=bytearray(src.b[entry.start:arr.start]+content+src.b[arr.end:entry.end]);struct.pack_into('<i',rec,arr.size_off-entry.start,len(content))
    root=p.pathmap[BASE];index=root.meta['count'];q=append_records(p,root,[bytes(rec)],0)
    new=inventory(q)[index];require(new['tag']==it['tag'] and new['rarity']==it['rarity'] and not new['equipped'] and get_effect_specs(q,index)==expected,'New equipment verification failed')
    for field in ('DropLayer','Score','StateFlags','bPlayerEquip'):
        require(q.pathmap[new['base']+'.'+field].value==src.pathmap[it['base']+'.'+field].value,'Template metadata changed')
    require(q.pathmap[new['base']+'.PresetNumbers'].meta['count']==0,'Preset linkage introduced')
    return q
