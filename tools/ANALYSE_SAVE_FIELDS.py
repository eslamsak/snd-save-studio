"""Enumerate every parsed field and all JSON key-config leaves; no writes to inputs."""
import csv,json,sys,hashlib
from collections import Counter,defaultdict
from pathlib import Path
from save_editor.core.snd_core import unwrap,InnerParser,encode_value,apply_changes,wrap
from save_editor.core.field_atlas import field_status,section,shape

def csvout(p,head,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(head);w.writerows(rows)

def analyse(paths,dest):
    dest=Path(dest);dest.mkdir(parents=True,exist_ok=True);summary={}
    for path in map(Path,paths):
        raw=path.read_bytes(); digest=hashlib.sha256(raw).hexdigest()
        if path.suffix.lower()=='.json':
            data=json.loads(raw);rows=[]
            def walk(o,parts):
                if isinstance(o,dict):
                    for k,v in o.items():walk(v,parts+[k])
                elif isinstance(o,list):
                    for i,v in enumerate(o):walk(v,parts+[str(i)])
                else:rows.append(('/'+'/'.join(parts),type(o).__name__,o,'Control binding; use game UI' if parts[0]=='data' else 'Metadata; preserve'))
            walk(data,[]);csvout(dest/'KEYCONFIG_FIELDS.csv',['json_pointer','type','value','classification'],rows);summary['KeyConfig']={'leaf_count':len(rows),'bindings':len(data['data']['keyConfig']['keyMappings']),'sha256':digest};continue
        w,b,h=unwrap(raw);p=InnerParser(b);kind='SlotData' if 'SlotSaveGame' in h['class'] else 'SystemData';statuses=Counter();groups=Counter();shapes=defaultdict(list);rows=[]
        for n in p.nodes:
            st=field_status(n);sec=section(n);statuses[st]+=1;groups[sec]+=1
            value=str(n.value) if n.value is not None else ''
            # Do not include account identifiers or exact header timestamps in exported report.
            if st=='Locked metadata':value='[preserved / omitted]'
            rows.append((n.path,n.type,n.kind,sec,st,n.editable,n.start,n.size,value,n.meta.get('count',''),n.note))
            shapes[(shape(n.path),n.type,st)].append(n)
        csvout(dest/f'{kind}_ALL_FIELDS.csv',['path','UE_type','encoding_kind','section','classification','codec_editable','offset','size','saved_value','collection_count','parser_note'],rows)
        variants=[]
        for (pat,typ,st),ns in sorted(shapes.items()):
            vals=[n.value for n in ns if n.value is not None]; nums=[v for v in vals if isinstance(v,(int,float)) and not isinstance(v,bool)];examples=[]
            if st!='Locked metadata':
                for v in vals:
                    if str(v) not in examples:examples.append(str(v))
                    if len(examples)>=5:break
            variants.append((pat,typ,st,len(ns),len(set(str(v) for v in vals)),min(nums) if nums and st!='Locked metadata' else '',max(nums) if nums and st!='Locked metadata' else '', ' | '.join(examples)))
        csvout(dest/f'{kind}_FIELD_SCHEMAS.csv',['normalized_path','type','classification','instances','distinct_observed_values','observed_min_NOT_game_limit','observed_max_NOT_game_limit','examples'],variants)
        # validate codec round trip all ordinary writable scalars with original values, no save change
        # Re-encoding strings with original encoding may normalize empty encodings, so only numeric/bool here.
        same={n.path:n.value for n in p.editable_nodes() if n.kind!='str' and n.value is not None}
        new=apply_changes(b,p,same);q=InnerParser(new);assert all(q.pathmap[k].value==v for k,v in same.items());assert unwrap(wrap(w,new))[1]==new;assert path.read_bytes()==raw
        summary[kind]={'sha256':digest,'class':h['class'],'nodes':len(p.nodes),'codec_editable':len(p.editable_nodes()),'schemas':len(shapes),'statuses':dict(statuses),'sections':dict(groups),'numeric_boolean_roundtrip':len(same),'warnings':p.warnings}
    (dest/'SUMMARY.json').write_text(json.dumps(summary,indent=2));return summary
if __name__=='__main__':
    print(json.dumps(analyse(sys.argv[2:],sys.argv[1]),indent=2))
