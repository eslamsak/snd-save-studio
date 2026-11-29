"""Experimental donor-based organ insertion. Only tag IDs are imported, never donor values or account data."""
from collections import defaultdict
import re
import struct
from .snd_core import InnerParser, require, encode_fstr, MAX_FIELDS, MAX_INPUT

BASE = 'Data.GameProgress.PlayerInventory.ConsumableItems'
ORGANS = re.compile(r'Inventory\.Money\.Organs\.[A-Za-z0-9_.]+\Z')
MONEY = 'ERmoInventoryItemType::Money'

def money_map(parser):
    outer = parser.pathmap.get(BASE)
    require(outer is not None and outer.type == 'MapProperty' and not outer.note, 'Inventory map unavailable')
    for i in range(outer.meta['count']):
        root = f'{BASE}[{i}]'
        if parser.pathmap[root+'.key'].value == MONEY:
            m = parser.pathmap.get(root+'.value.ItemCount')
            require(m is not None and m.type == 'MapProperty' and m.size_off is not None and not m.note, 'Unsupported money map')
            require(struct.unpack_from('<i', parser.b, m.start)[0] == 0, 'Money map has removal records; import refused')
            return m
    raise ValueError('Target money category is missing; import refused')

def money_records(parser):
    m = money_map(parser)
    rows = {}
    for i in range(m.meta['count']):
        p = f'{m.path}[{i}]'
        k = parser.pathmap[p+'.key']; t = parser.pathmap[p+'.key.TagName']; v = parser.pathmap[p+'.value']
        require(k.type == 'StructProperty' and k.meta.get('children') == 1 and t.type == 'NameProperty' and t.kind == 'str' and t.size_off is not None and v.type == 'IntProperty' and v.kind == 'i' and k.end == v.start, 'Unexpected inventory record shape')
        require(t.value not in rows, 'Duplicate inventory tag')
        rows[t.value] = (k,t,v)
    return m, rows

def missing_organs(target, reference):
    require(target.header['class'] == reference.header['class'] and 'SlotSaveGame' in target.header['class'], 'Two compatible slot saves are required')
    tm, tr = money_records(target); rm, rr = money_records(reference)
    require(tm.meta['params'] == rm.meta['params'], 'Inventory schema mismatch')
    return sorted(t for t in rr if t not in tr and len(t) <= 180 and ORGANS.fullmatch(t) and rr[t][2].value > 0)

def add_organs(target, reference, tags, quantity):
    """Return new plaintext; append only to an existing money map, keeping all old fields intact."""
    require(type(quantity) is int and 1 <= quantity <= 9999, 'Quantity must be an integer from 1 to 9999')
    tags = list(tags)
    require(0 < len(tags) <= 250 and len(tags) == len(set(tags)), 'Select 1–250 unique missing organs')
    require(set(tags) <= set(missing_organs(target, reference)), 'Unknown, existing or unsupported organ')
    m, records = money_records(target)
    templates = [r for tag,r in records.items() if ORGANS.fullmatch(tag)]
    require(bool(templates), 'No existing organ record template in target save')
    k,t,v = templates[0]
    require(t.encoding in ('ansi','utf16') and target.b[k.end-9:k.end] == b'\x05\x00\x00\x00None\x00', 'Unsupported organ key serialization')
    require(m.meta['count'] + len(tags) <= MAX_FIELDS, 'Inventory count limit exceeded')
    insert = bytearray()
    for tag in tags:
        encoded = encode_fstr(tag,t.encoding)
        record = bytearray(target.b[k.start:t.start] + encoded + target.b[t.end:k.end])
        struct.pack_into('<i',record,t.size_off-k.start,len(encoded))
        insert.extend(record); insert.extend(struct.pack('<i',quantity))
    out = bytearray(target.b[:m.end] + insert + target.b[m.end:])
    require(len(out) < MAX_INPUT, 'Save too large')
    struct.pack_into('<i',out,m.start+4,m.meta['count']+len(tags))
    parents = [n for n in target.nodes if n.size_off is not None and n.start <= m.start and n.end >= m.end]
    require(m in parents, 'Missing map size field')
    for n in parents:
        old=struct.unpack_from('<i',target.b,n.size_off)[0]
        require(0 <= old+len(insert) < MAX_INPUT, 'Property size limit exceeded')
        struct.pack_into('<i',out,n.size_off,old+len(insert))
    result = bytes(out); check = InnerParser(result)
    _, after = money_records(check)
    require(set(after) == set(records)|set(tags), 'Unexpected inventory membership change')
    require(all(after[tag][2].value == quantity for tag in tags), 'New quantity validation failed')
    for n in target.nodes:
        new = check.pathmap.get(n.path)
        require(new is not None and new.type == n.type and (not n.kind or new.value == n.value), 'Existing field changed: '+n.path)
    require(len(check.nodes) == len(target.nodes) + 3*len(tags), 'Unexpected new fields')
    return result
