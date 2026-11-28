#!/usr/bin/env python3
"""Small offline diagnostic manifest for *your own* Stupid Never Dies installation.
No game binary contents are copied or uploaded. Saves relative paths, sizes and timestamps.
"""
from __future__ import annotations
import json
import sys
from pathlib import Path
from datetime import datetime, timezone
from tkinter import Tk, filedialog, messagebox
from collections import Counter

EXTS={'.exe','.pak','.utoc','.ucas','.usmap','.uasset','.uexp','.ini'}

def collect(root:Path):
    entries=[]
    for p in root.rglob('*'):
        if not p.is_file() or p.suffix.lower() not in EXTS:continue
        try:
            st=p.stat()
            entries.append({'relative_path':p.relative_to(root).as_posix(),
                'type':p.suffix.lower(),'size_bytes':st.st_size,
                'modified_utc':datetime.fromtimestamp(st.st_mtime,timezone.utc).isoformat()})
        except OSError:continue
    entries.sort(key=lambda x:x['relative_path'].lower())
    return {'manifest_version':1,'game':'Stupid Never Dies',
            'notes':'No file contents, checksums, credentials, or player save data included.',
            'counts_by_type':dict(Counter(x['type'] for x in entries)),
            'files':entries}

if __name__=='__main__':
    gui=Tk();gui.withdraw()
    base=Path(sys.argv[1]) if len(sys.argv)>1 else Path(filedialog.askdirectory(title='Select Stupid Never Dies installation folder (not Saved/SaveGames)'))
    if not base.is_dir():
        print('No game installation folder provided.');sys.exit(2)
    data=collect(base)
    dest=Path(filedialog.asksaveasfilename(title='Save diagnostic manifest',initialfile='SND_Game_Assets_Manifest.json',
        defaultextension='.json',filetypes=[('JSON','*.json')])) if len(sys.argv)==1 else Path(sys.argv[2]) if len(sys.argv)>2 else Path.cwd()/'SND_Game_Assets_Manifest.json'
    if not str(dest) or dest==Path('.'):
        print('No destination selected');sys.exit(0)
    dest.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf-8')
    print(f'Scanned {len(data["files"])} relevant files. Manifest saved to: {dest}')
    if len(sys.argv)==1:messagebox.showinfo('Scan complete',f'Manifest created:\n{dest}\n\nYou can share this small JSON for planning a runtime mod. It includes relative file names and sizes only.')
