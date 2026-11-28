"""Read-only searchable OT effect database with a safe handoff to gear editing."""
from pathlib import Path
import json,csv,tkinter as tk
from tkinter import ttk,filedialog,messagebox
from ..core.snd_descriptions import effect_info,condition_info
from ..core.gear_effects_lab import observed_effects

FILE = Path(__file__).resolve().parents[1] / 'data' / 'effects_database.json'

def load_catalogue():
    return json.loads(FILE.read_text(encoding='utf-8'))['entries']

class EffectsBrowser(ttk.Frame):
    def __init__(self,editor,parent):
        super().__init__(parent)
        self.editor=editor
        self.records=load_catalogue()
        # Discover new effect IDs from the active save without guessing game semantics.
        try:
            existing={(r['effect_id'],r['condition_id']) for r in self.records}
            for pair,entry in observed_effects(editor.parser).items():
                if pair in existing:continue
                spec=entry['spec'];name,meaning,caveat,group=effect_info(spec.identifier)
                trigger,trigger_detail=condition_info(spec.trigger)
                self.records.append(dict(effect_id=spec.identifier,condition_id=spec.trigger,name=name,category=group,
                    simple_description=meaning,activation=trigger,activation_detail=trigger_detail,limitations=caveat,
                    evidence='NEW in currently loaded save; gameplay meaning not verified',latest_save_count=0,
                    saves_observed=[],saved_levels=[spec.level],examples=[]))
        except Exception:pass
        self.index={}
        self.search=tk.StringVar()
        self.filter=tk.StringVar(value='All categories')
        self.detail=tk.StringVar(value='Select an effect above for plain-English details and tested limits.')
        self.count=tk.StringVar()
        self._build()

    def _build(self):
        ttk.Label(self,text='OT Equipment Effects — Reference Library',font=('Segoe UI',16,'bold')).pack(anchor='w',pady=(0,4))
        tk.Label(self,text=f'{len(self.records)} observed effect/trigger combinations. These are the effects in your saves, not an official complete game catalogue.',
                 bg='#eaf2ff',fg='#17365f',padx=10,pady=8,anchor='w',wraplength=1100).pack(fill='x',pady=(0,7))
        bar=ttk.Frame(self);bar.pack(fill='x',pady=(0,8))
        ttk.Label(bar,text='Find an effect:').pack(side='left',padx=(0,6))
        ent=ttk.Entry(bar,textvariable=self.search,width=32);self.search_entry=ent;ent.pack(side='left',padx=(0,14))
        ttk.Label(bar,text='Type:').pack(side='left',padx=(0,6))
        kinds=['All categories']+sorted({r['category'] for r in self.records})
        ttk.Combobox(bar,textvariable=self.filter,values=kinds,state='readonly',width=20).pack(side='left')
        ttk.Label(bar,textvariable=self.count,foreground='#526477').pack(side='right')
        ttk.Button(bar,text='Export library CSV...',command=self.export_csv).pack(side='right',padx=(0,10))
        self.search.trace_add('write',lambda *_:self.refresh())
        self.filter.trace_add('write',lambda *_:self.refresh())
        frame=ttk.Frame(self);frame.pack(fill='both',expand=True)
        self.tree=ttk.Treeview(frame,columns=('name','category','condition','owned'),show='headings',height=12)
        for col,label,width in [('name','Effect',250),('category','Category',130),('condition','Works when...',300),('owned','In current save',105)]:
            self.tree.heading(col,text=label);self.tree.column(col,width=width,minwidth=90)
        self.tree.pack(side='left',fill='both',expand=True)
        scroll=ttk.Scrollbar(frame,orient='vertical',command=self.tree.yview);scroll.pack(side='right',fill='y');self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind('<<TreeviewSelect>>',self._show_selected)
        details=tk.Frame(self,bg='#ffffff',padx=14,pady=10,highlightthickness=1,highlightbackground='#cbd5e1')
        details.pack(fill='x',pady=(9,0))
        tk.Label(details,text='What it does / how it activates / what is still unknown',bg='white',fg='#1e293b',font=('Segoe UI',11,'bold')).pack(anchor='w')
        tk.Label(details,textvariable=self.detail,bg='white',fg='#334155',justify='left',anchor='nw',wraplength=1010,height=7).pack(fill='x',pady=(5,7))
        action=ttk.Frame(details);action.pack(fill='x')
        self.use_btn=ttk.Button(action,text='Choose this effect in Gear Builder',command=self._use)
        self.use_btn.pack(side='left')
        ttk.Label(action,text='Uses an effect template already present in your currently open save; it never edits immediately.',foreground='#64748b').pack(side='left',padx=12)
        self.refresh()

    def _in_current(self,rec):
        if self.editor.parser is None: return False
        try:return (rec['effect_id'],rec['condition_id']) in observed_effects(self.editor.parser)
        except Exception:return False

    def refresh(self):
        current=self.tree.selection() if hasattr(self,'tree') else []
        selected=self.index.get(current[0]) if current else None
        self.tree.delete(*self.tree.get_children());self.index={}
        q=self.search.get().lower().strip();kind=self.filter.get()
        restore=None
        for i,r in enumerate(self.records):
            if kind!='All categories' and r['category']!=kind: continue
            haystack=' '.join(str(r.get(k,'')) for k in ('name','category','simple_description','activation','activation_detail','effect_id','condition_id','limitations')).lower()
            if q not in haystack: continue
            iid=str(i);self.index[iid]=r
            avail=self._in_current(r)
            self.tree.insert('','end',iid=iid,values=(r['name'],r['category'],r['activation'],'Yes' if avail else 'No'))
            if selected is r:restore=iid
        self.count.set(f'{len(self.index)} shown')
        if restore:self.tree.selection_set(restore)
        elif self.tree.get_children():self.tree.selection_set(self.tree.get_children()[0])
        self._show_selected()

    def _show_selected(self,*_):
        sel=self.tree.selection();r=self.index.get(sel[0]) if sel else None
        if not r:
            self.detail.set('No matches. Try removing your search term.');self.use_btn.configure(state='disabled');return
        available=self._in_current(r)
        limitations=r['limitations']
        self.detail.set(f"{r['name']} — {r['category']}\nWHAT IT DOES: {r['simple_description']}\nWHEN: {r['activation']}. {r['activation_detail']}\nEVIDENCE: {r['evidence']}. Present in latest uploaded save {r['latest_save_count']} time(s).\nUNKNOWN: {limitations}\nSAVED LEVELS SEEN: {', '.join(map(str,r['saved_levels']))} (not bonus percentages).")
        self.use_btn.configure(state='normal' if available else 'disabled')

    def export_csv(self):
        path=filedialog.asksaveasfilename(title='Export current effects library',defaultextension='.csv',
            filetypes=[('CSV (Excel-compatible)','*.csv')],initialfile='SND_effects_library.csv',parent=self)
        if not path:return
        try:
            from pathlib import Path
            dest=Path(path)
            if dest.exists():raise ValueError('That file already exists. Choose a new filename to avoid overwriting it.')
            columns=['name','category','simple_description','activation','activation_detail','limitations',
                     'evidence','effect_id','condition_id','latest_save_count']
            with dest.open('x',encoding='utf-8-sig',newline='') as f:
                writer=csv.DictWriter(f,fieldnames=columns);writer.writeheader()
                for rec in self.records:writer.writerow({k:rec.get(k,'') for k in columns})
            messagebox.showinfo('Effects exported',f'Library saved to:\n{dest}',parent=self)
        except Exception as e:messagebox.showerror('Export failed',str(e),parent=self)

    def _use(self):
        sel=self.tree.selection();r=self.index.get(sel[0]) if sel else None
        if not r or not self._in_current(r):return
        self.editor.pending_library_effect=(r['effect_id'],r['condition_id'])
        self.editor.switch_tab(self.editor.tab_gear_lab)
