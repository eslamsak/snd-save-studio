"""Read-only Windows/Tk responsiveness diagnostic. Never writes a save."""
from __future__ import annotations
import sys
import time
from pathlib import Path
from save_editor.app import (
    CompleteSaveEditor, TAB_REFERENCE, TAB_GEAR_LAB,
    TAB_INVENTORY, TAB_RAW, TAB_BULK,
)

def main(path):
    source = Path(path).expanduser().resolve()
    if not source.is_file():
        raise SystemExit('Save file not found: '+str(source))
    app=CompleteSaveEditor()
    try:
        app.withdraw()
        timings=[]
        checks=[('Open and decrypt',lambda:app.load(source)),
                ('Reference Explorer',lambda:app.switch_tab(TAB_REFERENCE)),
                ('Equipment Studio',lambda:app.switch_tab(TAB_GEAR_LAB)),
                ('Items & Gear',lambda:app.switch_tab(TAB_INVENTORY)),
                ('Advanced Explorer',lambda:app.switch_tab(TAB_RAW)),
                ('Bulk Workshop',lambda:app.switch_tab(TAB_BULK)),
                ('Reference revisit',lambda:app.switch_tab(TAB_REFERENCE)),
                ('Equipment revisit',lambda:app.switch_tab(TAB_GEAR_LAB))]
        print('SND Save Editor v2.9 | UI timing diagnostic')
        print('Source:',source.name)
        for title, action in checks:
            start=time.perf_counter()
            action()
            app.update_idletasks()
            elapsed=time.perf_counter()-start
            timings.append((title, elapsed))
            print(f'{title:24s} {elapsed:8.3f} seconds',flush=True)
        print('\nNo game save was modified. Timings measure this computer only.')
    finally:
        app.destroy()

if __name__=='__main__':
    if len(sys.argv)<2:
        raise SystemExit('Usage: python BENCHMARK_PERFORMANCE.py "C:\\path\\to\\SlotData00.sav"')
    main(sys.argv[1])
