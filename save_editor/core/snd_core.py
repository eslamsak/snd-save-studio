"""Stupid Never Dies (2026 build) offline GVAS editor core.
This module does not modify existing files. All save writes are to explicitly chosen new paths.
Supported encryption: AES-256 ECB using the verified game-version key.
"""
from __future__ import annotations
import datetime as dt
import hashlib
import json
import math
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

KEY = bytes.fromhex('049c4e0bb2bda7137c03e330113956c9e60f7e0d77607542145f9ab62def75a4')
# A version-specific verification signature. Do not use as a generic decryption key test.
KNOWN_CT = bytes.fromhex('a219d86602e95763a142f02366c70fdd')
KNOWN_PT = bytes.fromhex('47564153030000000a020000f4030000')
MAX_INPUT = 100 * 1024 * 1024
MAX_FIELDS = 25000

class SaveError(Exception): pass


def require(flag, why):
    if not flag: raise SaveError(why)


def fstr(buf: bytes, pos: int, limit: int | None = None):
    if limit is None: limit = len(buf)
    require(0 <= pos <= limit - 4, 'Truncated FString length')
    n = struct.unpack_from('<i',buf,pos)[0]
    require(-250000 <= n <= 250000, 'Unreasonable FString length')
    if n == 0: return '', pos + 4, 'empty'
    size = n if n > 0 else -2*n
    end = pos + 4 + size
    require(end <= limit, 'Truncated FString data')
    raw = buf[pos+4:end]
    if n > 0:
        require(raw.endswith(b'\x00'), 'Unterminated ANSI FString')
        try: s=raw[:-1].decode('utf-8')
        except UnicodeDecodeError: s=raw[:-1].decode('cp1252')
        return s, end, 'ansi'
    require(raw.endswith(b'\x00\x00'), 'Unterminated Unicode FString')
    return raw[:-2].decode('utf-16le'), end, 'utf16'


def encode_fstr(s: str, encoding: str):
    if encoding == 'utf16':
        raw=s.encode('utf-16le') + b'\x00\x00'
        return struct.pack('<i', -(len(raw)//2)) + raw
    if encoding == 'empty' and not s: return b'\x00'*4
    raw=s.encode('utf-8')+b'\x00'
    return struct.pack('<i',len(raw))+raw


def parse_header(b: bytes):
    require(b[:4]==b'GVAS','Not a GVAS archive')
    require(len(b)>48,'Truncated GVAS archive')
    ver, ue4, ue5, maj, minor, patch, changelist = struct.unpack_from('<iiiHHHI',b,4)
    require(ver in (2,3) and ue5 >= 1000, 'Unsupported UE GVAS version')
    branch,pos,_=fstr(b,26)
    require(pos+8<=len(b),'Truncated custom version header')
    cv_fmt,cv_num = struct.unpack_from('<ii',b,pos)
    require(0<=cv_num<=1000,'Unreasonable custom version count')
    pos += 8+cv_num*20
    classname,pos,_=fstr(b,pos)
    require(pos<len(b),'Truncated save-class payload')
    # UE 5.4 ClassSerializationControlExtension
    if b[pos]==0: pos+=1
    return {'class':classname,'version':ver,'branch':branch,'engine':f'{maj}.{minor}.{patch}',
            'ue5_package_version':ue5,'first_property':pos,'custom_versions':cv_num}


def aes(data:bytes, key:bytes, decrypt:bool):
    require(len(data)%16==0, 'AES payload is not 16-byte aligned')
    x=Cipher(algorithms.AES(key),modes.ECB())
    op=x.decryptor() if decrypt else x.encryptor()
    return op.update(data)+op.finalize()


def tab_calc():
    t=[]
    for i in range(256):
        crc=i<<24
        for _ in range(8):
            crc=((crc<<1)&0xffffffff) ^ (0x04c11db7 if crc&0x80000000 else 0)
        t.append(crc)
    return tuple(t)
T = tab_calc()

def integrity(plaintext:bytes):
    s=hashlib.md5(plaintext).hexdigest().upper().encode('utf-16le')
    h=0
    for byte in s: h=((h >> 8) ^ T[(h ^ byte)&255]) & 0xffffffff
    return h

@dataclass
class Wrapper:
    original:bytes
    data_start:int
    ciphertext:bytes
    size:int
    hash32:int
    marker_prefix:bytes
    count_offset:int
    size_offset:int
    hash_offset:int
    ending:bytes
    header:dict


def parse_wrapper(raw:bytes)->Wrapper:
    require(len(raw)<MAX_INPUT,'Save exceeds size limit')
    hdr=parse_header(raw)
    require(hdr['class']=='/Script/Romeo.RmoCryptSaveGame','Not a Romeo encrypted save wrapper')
    # Preserve the entire original header/metadata and patch its offsets, never reconstruct the UE header.
    marker=(b'\x05\x00\x00\x00Data\x00\x0e\x00\x00\x00ArrayProperty\x00'
            b'\x01\x00\x00\x00\x0d\x00\x00\x00ByteProperty\x00\x00\x00\x00\x00')
    mark=raw.find(marker,hdr['first_property'])
    require(mark>=0,'Data ArrayProperty tag not found')
    off=mark+len(marker)
    require(off+9<len(raw),'Missing Data header')
    prop_size,flags,count=struct.unpack_from('<IBI',raw,off)
    require(flags==0 and prop_size==count+4, 'Unrecognised Data array encoding')
    start=off+9; end=start+count
    require(0<count<=MAX_INPUT and count%16==0 and end<len(raw),'Invalid encrypted data length')
    dsmark=(b'\x09\x00\x00\x00DataSize\x00\x0c\x00\x00\x00IntProperty\x00'
            b'\x00\x00\x00\x00\x04\x00\x00\x00\x00')
    require(raw[end:end+len(dsmark)]==dsmark,'DataSize tag mismatch')
    ds_off=end+len(dsmark)
    require(ds_off+4 < len(raw),'Truncated DataSize')
    size=struct.unpack_from('<I',raw,ds_off)[0]
    require(0<size<=count and count-size<16,'Invalid unpadded data size')
    dhmark=(b'\x09\x00\x00\x00DataHash\x00\x0f\x00\x00\x00UInt32Property\x00'
            b'\x00\x00\x00\x00\x04\x00\x00\x00\x00')
    hm=ds_off+4
    require(raw[hm:hm+len(dhmark)]==dhmark,'DataHash tag mismatch')
    hash_off=hm+len(dhmark)
    require(hash_off+4<=len(raw),'Truncated DataHash')
    hv=struct.unpack_from('<I',raw,hash_off)[0]
    return Wrapper(raw,start,raw[start:end],size,hv,raw[:off],off,ds_off,hash_off,raw[hash_off+4:],hdr)


def unwrap(raw:bytes, key:bytes=KEY):
    wrapper=parse_wrapper(raw)
    padded=aes(wrapper.ciphertext,key,True)
    plain=padded[:wrapper.size]
    require(padded[wrapper.size:]==b'\x00'*(len(padded)-wrapper.size),'Unexpected AES padding')
    require(integrity(plain)==wrapper.hash32,'Save integrity hash mismatch: wrong key, unsupported game build or damaged save')
    header=parse_header(plain)
    require(header['class'].startswith('/Script/Romeo.'),'Unexpected inner class')
    # Reencrypt check before enabling saving
    require(aes(padded,key,False)==wrapper.ciphertext,'AES roundtrip mismatch')
    return wrapper,plain,header


def wrap(wrapper:Wrapper,plain:bytes,key:bytes=KEY):
    require(plain.startswith(b'GVAS'), 'Edited inner save is not GVAS')
    padded=plain+b'\x00'*((-len(plain))%16)
    encrypted=aes(padded,key,False)
    result=(wrapper.marker_prefix + struct.pack('<IBI',len(encrypted)+4,0,len(encrypted)) + encrypted
            + wrapper.original[wrapper.data_start+len(wrapper.ciphertext):wrapper.size_offset]
            + struct.pack('<I',len(plain))
            + wrapper.original[wrapper.size_offset+4:wrapper.hash_offset]
            + struct.pack('<I',integrity(plain)) + wrapper.ending)
    wr,newpl,_=unwrap(result,key)
    require(newpl==plain,'Write-back verification failed')
    return result

@dataclass
class Node:
    path:str
    name:str
    type:str
    start:int
    end:int
    size:int
    size_off:int | None=None
    flags_off:int | None=None
    flags:int=0
    value:Any=None
    kind:str=''
    editable:bool=False
    encoding:str=''
    parent_path:str=''
    note:str=''
    meta:dict=field(default_factory=dict)


def read_typename(b:bytes,p:int,end:int,depth=0):
    require(depth<10,'Type nesting depth exceeded')
    typ,p,_=fstr(b,p,end)
    require(bool(typ and len(typ)<125 and all(31<ord(c)<127 for c in typ)),'Invalid type-name token '+repr(typ))
    require(p+4<=end,'Truncated type tree')
    n=struct.unpack_from('<i',b,p)[0];p+=4
    require(0<=n<=8,'Invalid type parameter count')
    params=[]
    for _ in range(n):
        node,p=read_typename(b,p,end,depth+1);params.append(node)
    return {'type':typ,'params':params},p

class InnerParser:
    def __init__(self,raw:bytes):
        self.b=raw
        self.header=parse_header(raw)
        self.nodes=[]
        self.pathmap={}
        self.warnings=[]
        self.total=0
        end=self.parse_properties(self.header['first_property'],len(raw),'',0)[1]
        require((end==len(raw) or (end+4==len(raw) and raw[end:]==b'\x00'*4)),f'Unexpected {len(raw)-end} bytes after GVAS properties at 0x{end:x}')

    def add(self,n:Node):
        if n.path in self.pathmap: n.path=f'{n.path}#at{n.start:x}'
        self.nodes.append(n);self.pathmap[n.path]=n

    def parse_properties(self,pos:int,end:int,parent:str,depth:int=0):
        require(depth<30, 'Property nesting too deep')
        entries=[]
        while pos<end:
            require(self.total < MAX_FIELDS, 'Too many property tags')
            start=pos
            name,pos,_=fstr(self.b,pos,end)
            if name=='None':
                return entries,pos
            require(bool(name) and len(name)<250 and all(ord(c)>=32 for c in name),'Invalid property name')
            t,pos=read_typename(self.b,pos,end)
            require(pos+5<=end,'Truncated property header')
            size, flags=struct.unpack_from('<iB',self.b,pos)
            size_off=pos; flags_off=pos+4; pos+=5
            require(0<=size<=end-pos,'Invalid property size')
            if flags&1: pos+=4
            if flags&2: pos+=16
            if flags&4:
                ext=self.b[pos];pos+=1
                if ext&2:pos+=1
            require(pos+size<=end,'Property crosses structure boundary')
            val_start=pos;val_end=pos+size
            path=parent+'.'+name if parent else name
            n=Node(path,name,t['type'],val_start,val_end,size,size_off,flags_off,flags,parent_path=parent,meta={'params':t['params']})
            self.total+=1; self.add(n); entries.append(n)
            before=len(self.nodes)
            try: self.decode_node(n,depth)
            except (SaveError,struct.error,UnicodeError,ValueError) as e:
                for discard in self.nodes[before:]: self.pathmap.pop(discard.path,None)
                del self.nodes[before:]
                n.note='Opaque: '+str(e)
            pos=val_end
        raise SaveError('Missing None terminator in '+(parent or 'root'))

    def add_element(self,parent:Node,index:int,ptype:str,pos:int,size:int,value=None,kind='',encoding=''):
        path=f'{parent.path}[{index}]'
        node=Node(path,f'[{index}]',ptype,pos,pos+size,size,parent_path=parent.path,
                  value=value,kind=kind,editable=bool(kind),encoding=encoding)
        self.add(node)
        return node

    def decode_node(self,n:Node,depth:int):
        b=self.b; p=n.start;sz=n.size;typ=n.type
        simple={'Int8Property':('b',1),'Int16Property':('h',2),'IntProperty':('i',4),
                'Int64Property':('q',8),'UInt16Property':('H',2),'UInt32Property':('I',4),
                'UInt64Property':('Q',8),'FloatProperty':('f',4),'DoubleProperty':('d',8),
                'ByteProperty':('B',1)}
        if typ=='BoolProperty':
            require(sz==0,'Non-tagged BoolProperty')
            n.value=bool(n.flags&0x10);n.kind='bool';n.editable=True
        elif typ in simple and sz==simple[typ][1]:
            fmt,_=simple[typ]; n.value=struct.unpack_from('<'+fmt,b,p)[0]
            n.kind=fmt;n.editable=True
        elif typ in ('StrProperty','NameProperty','EnumProperty'):
            s,q,encoding=fstr(b,p,n.end)
            require(q==n.end,'Unexpected extra bytes in FString')
            n.value=s;n.encoding=encoding;n.kind='str';n.editable=True
        elif typ=='StructProperty':
            if n.flags&8:
                n.note='Native/raw struct, read-only';return
            children,done=self.parse_properties(p,n.end,n.path,depth+1)
            require(done==n.end,'Partial tagged struct')
            n.meta['children']=len(children)
        elif typ=='ArrayProperty' and sz>=4:
            count=struct.unpack_from('<i',b,p)[0]
            require(0<=count<=MAX_FIELDS,'Invalid array count')
            subtype=n.meta['params'][0]['type'] if n.meta['params'] else ''
            n.meta['count']=count;n.meta['element_type']=subtype
            pos=p+4
            if subtype=='StructProperty':
                for idx in range(count):
                    el=self.add_element(n,idx,'StructElement',pos,0,value='0 fields')
                    a,done=self.parse_properties(pos,n.end,f'{n.path}[{idx}]',depth+1)
                    require(done>pos,'Struct element did not advance')
                    el.end=done; el.size=done-pos; el.value=f'{len(a)} fields'
                    pos=done
            elif subtype in simple:
                fmt,unit=simple[subtype]
                require(pos+count*unit==n.end,'Primitive array size mismatch')
                for idx in range(count):
                    off=pos+idx*unit
                    v=struct.unpack_from('<'+fmt,b,off)[0]
                    self.add_element(n,idx,subtype,off,unit,v,fmt)
                pos=n.end
            elif subtype in ('StrProperty','NameProperty','EnumProperty'):
                for idx in range(count):
                    st=pos;s,pos,encoding=fstr(b,pos,n.end)
                    self.add_element(n,idx,subtype,st,pos-st,s,'str',encoding)
            elif subtype=='BoolProperty' and pos+count==n.end:
                for idx in range(count): self.add_element(n,idx,'BoolProperty',pos+idx,1,bool(b[pos+idx]),'bytebool')
                pos=n.end
            else:
                n.note=f'Array of {subtype or "unknown"}, read-only raw data'
                return
            require(pos==n.end,'Array parse did not consume full value')
        elif typ in ('SetProperty','MapProperty'):
            require(sz>=8,'Collection too small')
            removed,count=struct.unpack_from('<ii',b,p)
            require(0<=count<=MAX_FIELDS and 0<=removed<=MAX_FIELDS,'Invalid Map/Set count')
            n.meta['count']=count
            cur=p+8
            params=n.meta['params']
            require(len(params)>=(2 if typ=='MapProperty' else 1),'Missing collection types')
            for idx in range(count):
                keytree=params[0]
                keypath=f'{n.path}[{idx}].key' if typ=='MapProperty' else f'{n.path}[{idx}]'
                cur,keyobj=self.parse_collection_item(cur,n.end,keytree,keypath,True,depth+1)
                if typ=='MapProperty':
                    valpath=f'{n.path}[{idx}].value'
                    cur,_=self.parse_collection_item(cur,n.end,params[1],valpath,False,depth+1)
            require(cur==n.end,'Collection payload not fully parsed')

        else:
            n.note='Unsupported property type, raw preservation (read-only)'

    def parse_collection_item(self,pos:int,end:int,tree:dict,path:str,is_key:bool,depth:int):
        require(depth<30,'Collection nesting too deep')
        typ=tree['type']; b=self.b
        simple={'Int8Property':('b',1),'Int16Property':('h',2),'IntProperty':('i',4),
                'Int64Property':('q',8),'UInt16Property':('H',2),'UInt32Property':('I',4),
                'UInt64Property':('Q',8),'FloatProperty':('f',4),'DoubleProperty':('d',8),
                'ByteProperty':('B',1)}
        if typ in simple:
            fmt,size=simple[typ]
            require(pos+size<=end,'Truncated collection number')
            val=struct.unpack_from('<'+fmt,b,pos)[0]
            node=Node(path,path.rsplit('.',1)[-1],typ,pos,pos+size,size,value=val,
                      kind=fmt,editable=not is_key)
            self.add(node)
            return pos+size,node
        if typ in ('StrProperty','NameProperty','EnumProperty'):
            val,newpos,enc=fstr(b,pos,end)
            node=Node(path,path.rsplit('.',1)[-1],typ,pos,newpos,newpos-pos,value=val,
                      kind='str',editable=not is_key,encoding=enc)
            self.add(node)
            return newpos,node
        if typ=='StructProperty':
            # Insert the parent before its children for logical tree ordering.
            # Register a placeholder and update its span after parsing completes.
            node=Node(path,path.rsplit('.',1)[-1],typ,pos,pos,0,meta={'children':0})
            self.add(node)
            children,newpos=self.parse_properties(pos,end,path,depth)
            node.end=newpos
            node.size=newpos-pos
            node.value=f'{len(children)} fields'
            node.meta['children']=len(children)
            if is_key:
                for child in self.nodes:
                    if child.path.startswith(path+'.'):
                        child.editable=False
            return newpos,node
        if typ in ('MapProperty','SetProperty'):
            require(pos+8<=end,'Truncated nested map/set')
            removed,count=struct.unpack_from('<ii',b,pos)
            require(0<=removed<=MAX_FIELDS and 0<=count<=MAX_FIELDS,'Bad nested collection header')
            node=Node(path,path.rsplit('.',1)[-1],typ,pos,pos,0,meta={'count':count,'params':tree['params']})
            self.add(node)
            ptr=pos+8
            for i in range(count):
                if typ=='MapProperty':
                    require(len(tree['params'])==2,'Invalid MapProperty generic types')
                    ptr,_=self.parse_collection_item(ptr,end,tree['params'][0],f'{path}[{i}].key',True,depth+1)
                    ptr,_=self.parse_collection_item(ptr,end,tree['params'][1],f'{path}[{i}].value',is_key,depth+1)
                else:
                    require(len(tree['params'])==1,'Invalid SetProperty generic type')
                    ptr,_=self.parse_collection_item(ptr,end,tree['params'][0],f'{path}[{i}]',True,depth+1)
            node.end=ptr;node.size=ptr-pos
            return ptr,node
        if typ=='ArrayProperty':
            require(len(tree['params'])==1,'Array missing element type')
            require(pos+4<=end,'Truncated nested array')
            count=struct.unpack_from('<i',b,pos)[0]
            require(0<=count<=MAX_FIELDS,'Invalid nested array count')
            node=Node(path,path.rsplit('.',1)[-1],typ,pos,pos,0,meta={'count':count})
            self.add(node)
            ptr=pos+4
            for i in range(count):ptr,_=self.parse_collection_item(ptr,end,tree['params'][0],f'{path}[{i}]',is_key,depth+1)
            node.end=ptr;node.size=ptr-pos
            return ptr,node
        raise SaveError('Unimplemented nested collection type '+typ)

    def editable_nodes(self): return [n for n in self.nodes if n.editable]


def parse_bool(new:Any)->bool:
    """Reject ambiguous booleans instead of silently turning mistypes into False."""
    if isinstance(new,bool):return new
    if isinstance(new,str):
        val=new.strip().lower()
        if val in ('true','yes','1','on'):return True
        if val in ('false','no','0','off'):return False
    if isinstance(new,int) and new in (0,1):return bool(new)
    raise SaveError('Boolean value must be True or False (or yes/no, 1/0).')


def is_protected_identifier(n:Node)->bool:
    """Existing save IDs/tags are NOT equivalent to additive unlock operations."""
    if n.kind!='str': return False
    name=n.name.lower()
    return (name=='tagname' or name.endswith('id') or name.endswith('flagname')
            or 'unlockflag' in name)


def _snd_prefix_nodes(parser:InnerParser, prefix:str):
    """Indexed prefix lookup, rather than scanning every node for every row."""
    from bisect import bisect_left
    keys=getattr(parser, '_snd_sorted_keys', None)
    if keys is None:
        keys=sorted(parser.pathmap)
        parser._snd_sorted_keys=keys
    pos=bisect_left(keys,prefix)
    result=[]
    while pos < len(keys) and keys[pos].startswith(prefix):
        result.append(parser.pathmap[keys[pos]])
        pos+=1
    # Keep the original save-field ordering for the context labels.
    return sorted(result, key=lambda node:node.start)


def map_key_context(parser:InnerParser,n:Node)->str:
    """Enclosing save-ID context with a per-parser cache and indexed descendants."""
    cache=parser.__dict__.setdefault('_snd_context_cache',{})
    if n.path in cache:
        return cache[n.path]
    path=n.path
    chunks=[]
    for m in re.finditer(r'\[\d+\]\.value(?=\.|$)',path):
        keypath=path[:m.start()]+m.group(0).replace('.value','.key')
        key=parser.pathmap.get(keypath)
        label=''
        if key and key.value is not None and key.type!='StructProperty':
            label=str(key.value)
        else:
            children=[q for q in _snd_prefix_nodes(parser,keypath+'.')
                      if q.value is not None and q.type!='StructProperty']
            if children:
                children=[q for q in children if not any(
                    r.path.startswith(q.path+'.') for r in children)]
                label=', '.join(f'{q.name}={q.value}' for q in children[:4])
        if label:chunks.append(label)
    for m in re.finditer(r'\[\d+\](?=\.)',path):
        prefix=path[:m.end()]
        parent=parser.pathmap.get(prefix)
        if not parent or parent.type!='StructElement':
            continue
        siblings=[q for q in _snd_prefix_nodes(parser,prefix+'.')
                  if q.path!=path and q.kind=='str' and is_protected_identifier(q)
                  and q.value and not q.path.startswith(path+'.')]
        if siblings:
            chunks.append(', '.join(f'{q.name}={q.value}' for q in siblings[:2]))
    result=' | '.join(dict.fromkeys(chunks))
    cache[n.path]=result
    return result


def encode_value(n:Node,new:Any):
    if n.kind=='bool':
        return None,parse_bool(new)
    if n.kind=='bytebool':
        value=parse_bool(new)
        return bytes([1 if value else 0]), value
    if n.kind=='str':
        value=str(new)
        require(len(value)<100000,'String too long')
        return encode_fstr(value, 'ansi' if n.encoding=='empty' else n.encoding),value
    if n.kind in 'bBhHiIqQfd' and n.kind:
        fmt=n.kind
        if fmt in 'fd':
            val=float(new)
            require(math.isfinite(val),'Nonfinite floating point not supported')
        else:
            val=int(str(new),0) if isinstance(new,str) else int(new)
        try: buf=struct.pack('<'+fmt,val)
        except (struct.error,OverflowError) as e: raise SaveError(f'Value out of range: {e}')
        return buf,val
    raise SaveError('Unsupported editable field kind')


def apply_changes(inner:bytes,parser:InnerParser,changes:dict):
    """Patch editable scalars/string elements. Update all enclosing UE property sizes for length changes."""
    if not changes: return inner
    patches=[]
    for path,value in changes.items():
        n=parser.pathmap.get(path)
        require(n is not None and n.editable,'Non-editable or missing field: '+path)
        raw,val=encode_value(n,value)
        if n.kind=='bool':
            old=bytes([inner[n.flags_off]])
            new=bytes([(old[0]|0x10) if val else (old[0]&~0x10)])
            patches.append((n.flags_off,n.flags_off+1,new,path))
        else:
            require(raw is not None,'No encoded value')
            patches.append((n.start,n.end,raw,path))
    patches.sort(key=lambda x:x[0]);
    for x,y in zip(patches,patches[1:]): require(x[1]<=y[0],'Overlapping changes')
    # All strings belong to existing serialized property tags/array element values. Adjust every covering property size.
    increments={}
    for start,end,new,path in patches:
        delta=len(new)-(end-start)
        if delta:
            parents=[n for n in parser.nodes if n.size_off is not None and n.start<=start and n.end>=end]
            require(bool(parents),'String value has no enclosing property')
            for p in parents:increments[p.size_off]=increments.get(p.size_off,0)+delta
    modified=bytearray(inner)
    for start,end,new,path in reversed(patches):modified[start:end]=new
    def adjusted_offset(old):
        return old+sum(len(data)-(end-start) for start,end,data,_ in patches if end<=old)
    for old_offset,delta in increments.items():
        orig=struct.unpack_from('<i',inner,old_offset)[0]
        val=orig+delta
        require(0<=val<=MAX_INPUT,'Property resizing invalid')
        struct.pack_into('<i',modified,adjusted_offset(old_offset),val)
    result=bytes(modified)
    # Verify the entire nested archive still deserializes with the same number of tags.
    check=InnerParser(result)
    for path in changes:
        require(path in check.pathmap,'Edited field disappeared from parsed archive: '+path)
    require(len(parser.nodes)==len(check.nodes),'Edit changed property tree unexpectedly')
    return result


def json_value(obj):
    if isinstance(obj,float) and not math.isfinite(obj): return str(obj)
    return obj


def report_for_save(sav_path,wrapper,inner,hdr,parser):
    return {'file':str(sav_path),'encrypted_size':len(wrapper.ciphertext),'inner_size':len(inner),
            'expected_hash':f'{wrapper.hash32:08x}','calculated_hash':f'{integrity(inner):08x}',
            'save_class':hdr['class'],'engine':hdr['engine'],
            'all_fields':[{'path':n.path,'type':n.type,'value':json_value(n.value),
                           'editable':n.editable,'protected_identifier':is_protected_identifier(n),
                           'map_keys':map_key_context(parser,n),
                           'size':n.size,'note':n.note} for n in parser.nodes]}

# Known tag IDs observed in independently created saves, not a complete unlock catalogue.
KNOWN_UNLOCK_TAGS = (
    'StoryProgress.Unlock.BiteAction',
    'StoryProgress.Unlock.ZombieSkillAction',
    'StoryProgress.Unlock.RideCleaner',
    'StoryProgress.Unlock.InstantSkillAction',
    'StoryProgress.Unlock.EnemyEXAttack',
    'StoryProgress.Unlock.DavyBurstAction',
    'StoryProgress.Unlock.DullahanAttachHead',
    'StoryProgress.Unlock.KOM2SecondBattle',
)
UNLOCK_PATH = 'Data.GameProgress.StoryProgress.OverwriteUnlockFlags'


def existing_unlocks(parser:InnerParser):
    arr=parser.pathmap.get(UNLOCK_PATH)
    if arr is None: return []
    require(arr.type=='ArrayProperty' and arr.meta.get('element_type')=='StructProperty',
            'Unrecognised unlock array format')
    result=[]
    for idx in range(arr.meta['count']):
        n=parser.pathmap.get(f'{UNLOCK_PATH}[{idx}].TagName')
        require(n is not None and n.kind=='str', 'Unrecognised unlock element format')
        result.append(n.value)
    return result


def append_known_unlocks(inner:bytes, parser:InnerParser, tags:list[str]):
    """Add independently observed GameplayTag struct array records without replacing existing IDs.
    Offline parser/cryptographic validation only; behaviour in game must be tested.
    """
    if not tags: return inner
    require(len(set(tags))==len(tags),'Duplicate unlock requested')
    require(all(tag in KNOWN_UNLOCK_TAGS for tag in tags),
            'Only independently observed unlock tags are supported')
    arr=parser.pathmap.get(UNLOCK_PATH)
    require(arr and arr.type=='ArrayProperty' and arr.meta.get('count',0)>0,
            'Unlock array is unavailable/empty in this save')
    original=existing_unlocks(parser)
    require(all(t not in original for t in tags),'One or more unlocks already present')
    require(arr.meta['count']+len(tags)<=MAX_FIELDS,'Too many unlocks')
    idx=arr.meta['count']-1
    element=parser.pathmap[f'{UNLOCK_PATH}[{idx}]']
    tag_node=parser.pathmap[f'{UNLOCK_PATH}[{idx}].TagName']
    require(element.type=='StructElement' and tag_node.type=='NameProperty',
            'Unexpected GameplayTag record structure')
    require(tag_node.encoding in ('ansi','utf16') and tag_node.size_off is not None,
            'Unexpected tag serialization')
    # The template must contain EXACTLY one TagName field and a None terminator.
    subnodes=[n for n in parser.nodes if n.path.startswith(element.path+'.')]
    require(len(subnodes)==1 and subnodes[0] is tag_node,'Unlock record has additional unexpected fields')
    require(inner[element.end-9:element.end]==b'\x05\x00\x00\x00None\x00',
            'Expected tagged struct terminator missing')
    rel_start=tag_node.start-element.start
    rel_end=tag_node.end-element.start
    rel_sizeoff=tag_node.size_off-element.start
    template=inner[element.start:element.end]
    newelements=[]
    for tag in tags:
        encoded=encode_fstr(tag,tag_node.encoding)
        record=bytearray(template[:rel_start]+encoded+template[rel_end:])
        struct.pack_into('<i',record,rel_sizeoff,len(encoded))
        newelements.append(bytes(record))
    insertion=b''.join(newelements)
    out=bytearray(inner[:arr.end]+insertion+inner[arr.end:])
    struct.pack_into('<i',out,arr.start,arr.meta['count']+len(tags))
    delta=len(insertion)
    # All tagged properties whose value fully contains the insertion expand by its size.
    parents=[n for n in parser.nodes if n.size_off is not None
             and n.start<arr.end and n.end>=arr.end and n.start<=arr.start]
    require(arr in parents,'Unlock array property size not found')
    for node in parents:
        orig=struct.unpack_from('<i',inner,node.size_off)[0]
        require(0<=orig+delta<MAX_INPUT,'Property size exceeds limits')
        struct.pack_into('<i',out,node.size_off,orig+delta)
    modified=bytes(out)
    check=InnerParser(modified)
    require(existing_unlocks(check)==original+tags, 'Unlock array insertion validation failed')
    for n in parser.nodes:
        if n.editable and n.path in check.pathmap:
            require(check.pathmap[n.path].value==n.value,
                    'Existing field changed during append: '+n.path)
    return modified
