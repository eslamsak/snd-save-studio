import sys,time,hashlib
from pathlib import Path
from save_editor.core.snd_core import unwrap,wrap,InnerParser,apply_changes
from save_editor.core.gear_effects_lab import inventory,get_effect_specs
from save_editor.core.gear_max import plan_max,target_level
from save_editor.core.gear_rules_v27 import skill_kind

def run(path):
    path=Path(path); raw=path.read_bytes(); start=time.perf_counter();w,b,h=unwrap(raw);p=InnerParser(b); a=inventory(p); print('Parse + index',round(time.perf_counter()-start,3),'s',len(a),'items')
    start=time.perf_counter(); changes,plans,c=plan_max(p,range(len(a)));print('Plan',round(time.perf_counter()-start,3),'s',c);assert not plans and changes
    new=apply_changes(b,p,changes);out=wrap(w,new);_,plain,_=unwrap(out);assert plain==new; q=InnerParser(plain);assert not q.warnings and len(q.nodes)==len(p.nodes)
    for k,n in p.pathmap.items():
        assert q.pathmap[k].value==changes.get(k,n.value),k
    for i in a:
        old=get_effect_specs(p,i['index']);now=get_effect_specs(q,i['index']);assert len(old)==len(now)
        for x,y in zip(old,now):assert x.identifier==y.identifier and x.trigger==y.trigger and y.level==target_level(x)
    assert not plan_max(q,range(len(a)))[0];assert path.read_bytes()==raw
    print('PASS all fields, IDs, conditions, levels, encrypted round trip, idempotence, source untouched; total edit/verification',round(time.perf_counter()-start,3),'s')
    return c
if __name__=='__main__':run(sys.argv[1])
