"""Read-only comparison of serialized save records. Never writes or merges saves."""
from bisect import bisect_left
from collections import Counter
import json,re
from pathlib import Path
from .snd_core import InnerParser, unwrap, require, json_value, MAX_INPUT


OBSERVED_LATE_STORY_TAGS = ('StoryProgress.Unlock.DullahanAttachHead', 'StoryProgress.Unlock.KOM2SecondBattle')

def load_for_comparison(path):
    path=Path(path)
    require(path.stat().st_size<MAX_INPUT,'Save exceeds size limit')
    _,inner,h=unwrap(path.read_bytes())
    return InnerParser(inner)

def safe_path(path):
    return (path.startswith(('Data.GameProgress.','Data.GameStats.','Data.GameOption.'))
            and not re.search(r'(steam.?id|account.?id|user.?id|player.?id|unique.?net.?id|platform.?id)',path,re.I))

def dump(v):return json.dumps(v,sort_keys=True,ensure_ascii=False,allow_nan=False)

def compare(a,b):
    """A=earlier, B=later. Collection keys use actual serialized values, not indices.
    Arrays of complex structures use exact records as a multiset, not claimed item matches.
    The result intentionally omits header/account information. Remains private gameplay data.
    """
    require(a.header['class']==b.header['class'],'Compare two saves of the same class')
    def snapshot(p):
        keys=sorted(p.pathmap)
        def record(prefix):
            n=p.pathmap.get(prefix)
            if n is None:return None
            if n.kind:return json_value(n.value) if safe_path(n.path) else None
            fields={}
            for marker in (prefix+'.',prefix+'['):
                i=bisect_left(keys,marker)
                while i<len(keys) and keys[i].startswith(marker):
                    q=p.pathmap[keys[i]]
                    if q.kind and safe_path(q.path):fields[q.path[len(prefix):]]=json_value(q.value)
                    i+=1
            return fields if fields else {'type':n.type,'count':n.meta.get('count')}
        collections={}; scalars={}; schemas=Counter(); inventory={}
        for n in p.nodes:
            if not safe_path(n.path):continue
            schemas[(re.sub(r'\[\d+\]','[]',n.path),n.type)]+=1
            if '[' not in n.path and n.kind:scalars[n.path]=json_value(n.value)
            if '[' not in n.path and n.type in ('MapProperty','SetProperty','ArrayProperty'):
                count=n.meta.get('count'); members=None
                if count is not None and not n.note:
                    if n.type=='MapProperty':
                        rows=[(dump(record(f'{n.path}[{i}].key')),record(f'{n.path}[{i}].value')) for i in range(count)]
                        if len({k for k,_ in rows})==len(rows):members=dict(rows)
                    else:members=dict(Counter(dump(record(f'{n.path}[{i}]')) for i in range(count)))
                collections[n.path]={'type':n.type,'count':count,'members':members}
            m=re.fullmatch(r'(Data\.GameProgress\.PlayerInventory\.ConsumableItems\[\d+\])\.value\.ItemCount\[\d+\]\.value',n.path)
            if m and n.kind:
                k=dump([record(m[1]+'.key'),record(n.path[:-5]+'key')]);require(k not in inventory,'Duplicate inventory key');inventory[k]=json_value(n.value)
        collections['Data.GameProgress.PlayerInventory.ConsumableItems (keyed item quantities)']={'type':'Derived key map','count':len(inventory),'members':inventory}
        return collections,scalars,schemas
    ac,as_,ash=snapshot(a);bc,bs,bsh=snapshot(b)
    def changes(x,y):
        return [{'key':k,'earlier':x.get(k),'later':y.get(k),'status':'added' if k not in x else 'removed' if k not in y else 'changed'} for k in sorted(x.keys()|y.keys()) if k not in x or k not in y or x[k]!=y[k]]
    rows=[]
    for k in sorted(ac.keys()|bc.keys()):
        x=ac.get(k,{});y=bc.get(k,{});m=x.get('members');n=y.get('members')
        # Do not treat failed parsing as an empty collection.
        comparable=(not x or m is not None) and (not y or n is not None)
        d=changes(m or {},n or {}) if comparable else None
        rows.append({'path':k,'type':y.get('type',x.get('type')),'earlier_count':x.get('count'),'later_count':y.get('count'),'changes':d})
    return {'method':'Read-only saved values. Maps matched by key; arrays/sets by record multiset (order ignored). No claimed completion percentage.','collections':rows,'scalar_changes':changes(as_,bs),'schema':[{'pattern':k[0],'type':k[1],'earlier_count':ash[k],'later_count':bsh[k]} for k in sorted(ash.keys()|bsh.keys())]}
