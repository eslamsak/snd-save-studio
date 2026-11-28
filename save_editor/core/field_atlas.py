"""Read-only classification and shared scalar edit guard. No guessed game limits."""
import re
from .snd_core import is_protected_identifier, encode_value, require

def field_status(n):
    p=n.path
    if p.startswith('Header.') or p=='SteamID':return 'Locked metadata'
    if not n.editable:return 'Structure / opaque'
    if is_protected_identifier(n) or (n.kind=='str' and '[' in p):return 'Protected identifier'
    if n.name=='EffectLevel' and isinstance(n.value,(int,float)) and n.value<0:return 'Fixed sentinel'
    if p.startswith('Data.GameStats.') or '.DungeonResult.' in p:return 'Historical record'
    if p.startswith('Data.GameOption.SoundManagerConfig.'):return 'Known setting'
    if p.startswith('Data.GameOption.GameConfig.'):return 'Setting / range unverified'
    if '.PlayerInventory.ConsumableItems[' in p and n.name=='value' and n.kind in ('i','q','I','Q'):return 'Inventory quantity'
    if '.PlayerInventory.EquipmentItems[' in p and n.name=='EffectLevel':return 'Equipment level'
    if '.PlayerGrow.' in p and n.name in ('TotalExp','BiteCounter','value') and n.kind in ('i','q','I','Q'):return 'Growth counter'
    return 'Experimental scalar'

def section(n):
    p=n.path
    if p.startswith('Data.GameProgress.'):return p.split('.')[2].split('[')[0]
    if p.startswith('Data.GameStats.'):return 'GameStats'
    if p.startswith('Data.GameOption.'):return p.split('.')[2].split('[')[0]
    if p.startswith('Header.'):return 'Header'
    return p.split('.')[0]

def validate_edit(n,value,allow_ids=False):
    status=field_status(n)
    require(status not in ('Locked metadata','Structure / opaque','Fixed sentinel'), 'This field is locked: '+status)
    require(status!='Protected identifier' or allow_ids,'Protected identifier: use explicit advanced opt-in')
    _,v=encode_value(n,value)
    if status=='Known setting':require(0<=v<=1,'Audio volume must be between 0 and 1')
    if status in ('Inventory quantity','Growth counter','Equipment level'):require(v>=0,'Negative quantity/level is not supported')
    return v

def shape(path):return re.sub(r'\[\d+\]','[]',path)
