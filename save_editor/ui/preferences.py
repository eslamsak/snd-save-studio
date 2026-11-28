"""Small, optional local UI preferences file (never contains game saves)."""
from __future__ import annotations
import json
import os
from pathlib import Path

DEFAULTS = {'font_size':10, 'high_contrast':False, 'compact_tables':False, 'easy_mode':True}


def config_path() -> Path:
    home = os.environ.get('APPDATA')
    if home:
        return Path(home) / 'SND Save Studio' / 'preferences.json'
    return Path(os.environ.get('XDG_CONFIG_HOME',str(Path.home()/'.config'))) / 'snd-save-studio' / 'preferences.json'


def read_preferences() -> dict:
    prefs=DEFAULTS.copy()
    try:
        obj=json.loads(config_path().read_text(encoding='utf8'))
        if isinstance(obj,dict):
            prefs['font_size']=max(9,min(17,int(obj.get('font_size',10))))
            for key in ('high_contrast','compact_tables','easy_mode'):
                if type(obj.get(key)) is bool:prefs[key]=obj[key]
    except (FileNotFoundError,ValueError,TypeError,OSError):pass
    return prefs


def write_preferences(prefs:dict) -> bool:
    try:
        path=config_path();path.parent.mkdir(parents=True,exist_ok=True)
        payload={k:prefs[k] for k in DEFAULTS}
        temp=path.with_suffix('.json.tmp')
        temp.write_text(json.dumps(payload,indent=2)+'\n',encoding='utf8')
        temp.replace(path)
        return True
    except (OSError,TypeError,KeyError):
        # Preferences must never prevent opening/editing a save.
        return False
