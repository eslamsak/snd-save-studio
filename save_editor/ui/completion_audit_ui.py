"""Progress and reference-save workspace. Comparisons never alter a save."""
import json
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from ..core.completion_audit import inspect_progress
from ..core.save_compare import load_for_comparison, compare
from ..core.reference_import import missing_organs, add_organs
from ..core.snd_core import wrap, require
from ..core.safe_io import assert_source_unchanged, write_verified_new_copy

class CompletionAuditPage(ttk.Frame):
    PAGE = 100
    def __init__(self, editor, parent):
        super().__init__(parent)
        self.editor = editor
        self.report = inspect_progress(editor.parser.nodes)
        self.reference = None; self.comparison = None; self.candidates = []
        self.rows = []; self.filtered = []; self.page = 0
        self.query = tk.StringVar(); self.status = tk.StringVar(value='Load a reference slot save to compare.')
        self.counts = tk.StringVar(value='No reference loaded')
        self.quantity = tk.StringVar(value='1'); self._job = None
        hero = tk.Frame(self,bg='#171b36',padx=16,pady=13); hero.pack(fill='x',pady=(0,10))
        icon=editor._get_visual_icon('completion')
        if icon: tk.Label(hero,image=icon,bg='#171b36').pack(side='left',padx=(0,12))
        tk.Label(hero,text='PROGRESSION STUDIO',bg='#171b36',fg='#ffffff',font=('Segoe UI',17,'bold')).pack(anchor='w')
        tk.Label(hero,text='Inspect milestones • compare saves • import missing organs',bg='#171b36',fg='#c5c2ef',font=('Segoe UI',10)).pack(anchor='w')
        actions=ttk.Frame(self); actions.pack(fill='x',pady=(0,8))
        ttk.Button(actions,text='1  Load reference save…',style='Accent.TButton',command=self.load_reference).pack(side='left')
        ttk.Button(actions,text='Export audit JSON',command=self.export).pack(side='right')
        ttk.Label(self,textvariable=self.status,style='Sub.TLabel',wraplength=760).pack(anchor='w',pady=(0,8))
        style=ttk.Style(self)
        style.configure('Progress.TNotebook',background='#f5f6fb',borderwidth=0)
        style.configure('Progress.TNotebook.Tab',padding=(15,9),font=('Segoe UI',10,'bold'))
        style.map('Progress.TNotebook.Tab',background=[('selected','#6153bf'),('!selected','#e7e9f4')],foreground=[('selected','#ffffff'),('!selected','#313264')])
        self.book=ttk.Notebook(self,style='Progress.TNotebook');self.book.pack(fill='both',expand=True)
        overview=ttk.Frame(self.book,padding=8); self.book.add(overview,text='Overview')
        ttk.Label(overview,text='Observed progression records (not a completion percentage)',style='Section.TLabel').pack(anchor='w',pady=(0,8))
        milestones=ttk.Frame(overview);milestones.pack(fill='x',pady=(0,8))
        for title,value,asset in [('Story records',self.report['sections']['StoryProgress']['fields'],'story'),('Dungeon records',self.report['sections']['DungeonProgress']['fields'],'items'),('Observed sections',sum(bool(v['fields']) for v in self.report['sections'].values()),'completion')]:
            tile=tk.Frame(milestones,bg='#ffffff',padx=12,pady=8,highlightthickness=1,highlightbackground='#dcdcee');tile.pack(side='left',fill='both',expand=True,padx=(0,6))
            img=editor._get_visual_icon(asset,28)
            if img:tk.Label(tile,image=img,bg='#ffffff').pack(side='left',padx=(0,8))
            tk.Label(tile,text=title,bg='#ffffff',fg='#475569',font=('Segoe UI',9)).pack(anchor='w')
            tk.Label(tile,text=str(value),bg='#ffffff',fg='#6153bf',font=('Segoe UI',17,'bold')).pack(anchor='w')
        tree=self.table(overview,('Progress section','Records','Scalars','True flags','False flags'),(280,85,85,85,85))
        for name,d in self.report['sections'].items():
            tree.insert('','end',values=(name,d['fields'],d['scalar_fields'],d['true_flags'],d['false_flags']))
        diff=ttk.Frame(self.book,padding=8);self.book.add(diff,text='Compare records')
        bar=ttk.Frame(diff);bar.pack(fill='x',pady=(0,5))
        ttk.Label(bar,text='Filter:').pack(side='left');ttk.Entry(bar,textvariable=self.query,width=28).pack(side='left',padx=5,fill='x',expand=True)
        ttk.Button(bar,text='Export private JSON',command=self.export_comparison).pack(side='right')
        ttk.Label(diff,textvariable=self.counts,style='Sub.TLabel').pack(anchor='w')
        nav=ttk.Frame(diff);nav.pack(side='bottom',fill='x',pady=(5,0))
        ttk.Button(nav,text='Previous',command=lambda:self.turn(-1)).pack(side='left');ttk.Button(nav,text='Next',command=lambda:self.turn(1)).pack(side='left')
        self.page_label=tk.StringVar(value='');ttk.Label(nav,textvariable=self.page_label).pack(side='left',padx=8)
        ttk.Button(nav,text='Inspect selected record',command=self.details).pack(side='right')
        self.diff=self.table(diff,('Section / parameter','Target','Reference','Changes'),(340,110,110,100));self.diff.bind('<Double-1>',lambda e:self.details())
        imp=ttk.Frame(self.book,padding=8);self.book.add(imp,text='Missing organs (beta)')
        ttk.Label(imp,text='2  Choose missing organs',style='Section.TLabel').pack(anchor='w')
        ttk.Label(imp,text='Only missing organ IDs from the reference are eligible. Quantity is chosen by you. No donor quantities, story flags, or account fields are copied.',wraplength=700).pack(anchor='w',pady=(4,8))
        footer=ttk.Frame(imp);footer.pack(side='bottom',fill='x',pady=(6,0))
        controls=ttk.Frame(footer);controls.pack(fill='x')
        ttk.Button(controls,text='Select all',command=lambda:self.organs.selection_set(self.organs.get_children())).pack(side='left')
        ttk.Label(controls,text='Quantity per organ:').pack(side='left',padx=(10,3));ttk.Entry(controls,textvariable=self.quantity,width=7).pack(side='left')
        ttk.Button(controls,text='3  Export separate copy…',style='SafeCopy.TButton',command=self.import_organs).pack(side='right')
        ttk.Label(footer,text='Experimental insertion: structural verification only. Export or discard other staged changes first. Back up before in-game testing.',wraplength=700,style='Sub.TLabel').pack(anchor='w',pady=(6,0))
        self.organs=self.table(imp,('Missing organ ID',),(640,));self.organs.configure(selectmode='extended')
        self.query.trace_add('write',self.schedule_filter)

    def table(self,parent,headers,widths):
        pane=ttk.Frame(parent);pane.pack(fill='both',expand=True,pady=(4,0))
        cols=tuple(str(i) for i in range(len(headers)))
        tree=ttk.Treeview(pane,columns=cols,show='headings',selectmode='browse',height=5)
        for c,label,width in zip(cols,headers,widths):tree.heading(c,text=label);tree.column(c,width=width,minwidth=70,stretch=c=='0')
        bar=ttk.Scrollbar(pane,orient='vertical',command=tree.yview);tree.configure(yscrollcommand=bar.set)
        bar.pack(side='right',fill='y');tree.pack(side='left',fill='both',expand=True)
        tree.tag_configure('changed',background='#eeeafb');tree.tag_configure('alternate',background='#f4f7fb')
        return tree

    def load_reference(self):
        path=filedialog.askopenfilename(parent=self,title='Select reference slot save',filetypes=[('Save files','*.sav')])
        if not path:return
        try:
            reference=load_for_comparison(path); result=compare(self.editor.parser,reference)
            rows=[]
            for r in result['collections']:
                d=r['changes']; old=r['earlier_count'];new=r['later_count']
                if d or old!=new or d is None:
                    rows.append((r['path'],old,new,len(d) if d is not None else 'Unknown',r))
            for r in result['scalar_changes']:
                rows.append((r['key'],r['earlier'],r['later'],r['status'],r))
            try: candidates=missing_organs(self.editor.parser,reference); note=f'{len(candidates)} missing organs eligible.'
            except Exception as err: candidates=[]; note='Organ import unavailable: '+str(err)
            self.reference=reference;self.comparison=result;self.rows=rows;self.candidates=candidates
            self.organs.delete(*self.organs.get_children())
            for i,tag in enumerate(candidates): self.organs.insert('','end',iid=str(i),values=(tag,),tags=('alternate',) if i%2 else ())
            self.status.set(f'Reference loaded. {len(rows)} changed or unresolved groups. {note}');self.apply_filter();self.book.select(1)
        except Exception as err: messagebox.showerror('Comparison failed',str(err),parent=self)

    def schedule_filter(self,*_):
        if self._job is not None:self.after_cancel(self._job)
        self._job=self.after(120,self.apply_filter)

    def apply_filter(self):
        if self._job is not None:self.after_cancel(self._job)
        self._job=None;tokens=self.query.get().casefold().split()
        self.filtered=[r for r in self.rows if all(t in str(r[0]).casefold() for t in tokens)]
        self.page=0;self.render_page()

    def render_page(self):
        self.diff.delete(*self.diff.get_children());start=self.page*self.PAGE
        for i,r in enumerate(self.filtered[start:start+self.PAGE],start):
            label=r[0].removeprefix('Data.GameProgress.').removeprefix('Data.')
            self.diff.insert('','end',iid=str(i),values=(label,*('—' if v is None else v for v in r[1:4])),tags=('alternate',) if i%2 else ())
        self.counts.set(f'{len(self.filtered)} matching groups • target → reference (not necessarily earlier → later)')
        self.page_label.set(f'{start+1 if self.filtered else 0}–{min(start+self.PAGE,len(self.filtered))} of {len(self.filtered)}')

    def turn(self,step):
        self.page=max(0,min(self.page+step,max(0,(len(self.filtered)-1)//self.PAGE)));self.render_page()

    def details(self):
        selected=self.diff.selection()
        if not selected:return
        row=self.filtered[int(selected[0])][-1]
        win=tk.Toplevel(self);win.title('Private record differences');win.geometry('800x520')
        pane=ttk.Frame(win,padding=10);pane.pack(fill='both',expand=True)
        text=tk.Text(pane,wrap='word',font=('Consolas',10));scroll=ttk.Scrollbar(pane,command=text.yview);text.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right',fill='y');text.pack(fill='both',expand=True)
        text.insert('1.0',json.dumps(row,indent=2,ensure_ascii=False,allow_nan=False));text.configure(state='disabled')

    def export_json(self,report,name):
        path=filedialog.asksaveasfilename(parent=self,defaultextension='.json',initialfile=name,filetypes=[('JSON report','*.json')])
        if not path:return
        try:
            payload=json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False)
            with open(path,'x',encoding='utf-8') as f:f.write(payload)
            messagebox.showinfo('Exported','Report created. No game save was changed.',parent=self)
        except OSError as err:messagebox.showerror('Export failed',str(err),parent=self)

    def export(self): self.export_json(self.report,'SND_Completion_Audit.json')
    def export_comparison(self):
        if not self.comparison:return messagebox.showinfo('No reference','Load a reference save first.',parent=self)
        if messagebox.askyesno('Private gameplay report','The report contains gameplay values. Keep it private unless authorised to share. Export?',parent=self):
            self.export_json(self.comparison,'SND_Private_Comparison.json')

    def import_organs(self):
        e=self.editor
        try:
            require(self.reference is not None,'Load a reference slot save first')
            require(not (e.changes or e.added_tags or e.gear_effect_plans),'Export or discard existing staged edits before importing')
            tags=[self.candidates[int(i)] for i in self.organs.selection()];qty=int(self.quantity.get())
            require(bool(tags),'Select missing organs first')
            if not messagebox.askyesno('Experimental import',f'Add {len(tags)} missing organ IDs at quantity {qty} each to a NEW save copy? No other save fields will be intentionally changed. Game acceptance is unverified.',parent=self):return
            assert_source_unchanged(e.file,e.source_hash)
            result=add_organs(e.parser,self.reference,tags,qty);output=wrap(e.wrapper,result)
            dest=filedialog.asksaveasfilename(parent=self,defaultextension='.sav',initialfile=e.file.stem+'_ORGANS_BETA.sav',filetypes=[('Save files','*.sav')])
            if not dest:return
            assert_source_unchanged(e.file,e.source_hash);write_verified_new_copy(Path(dest),output)
            messagebox.showinfo('Verified copy exported','Original unchanged. Back up your game saves and test the new copy in-game.',parent=self)
        except Exception as err:messagebox.showerror('Import refused',str(err),parent=self)

    def destroy(self):
        if self._job is not None:self.after_cancel(self._job);self._job=None
        super().destroy()
