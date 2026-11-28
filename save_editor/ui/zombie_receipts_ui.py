"""Explicitly experimental Zombie Receipt rarity research page, separate-copy only."""
from __future__ import annotations
import json
import os
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from ..core.snd_core import unwrap,wrap,InnerParser,SaveError,require
from ..core.zombie_receipts_core import purchased_receipts,summary,experimental_filter_purchased,export_csv

HELP=('The save holds PURCHASED receipt IDs, not a confirmed list of randomly offered cards.\n'
      'Filtering purchases is NOT proven to filter level-up offers, and may remove Bessie unlocks.\n'
      'For guaranteed Legendary-only choices the game\'s runtime selection routine must be modded.\n'
      'This tab changes nothing unless you deliberately export a SEPARATE TEST COPY.')

class ZombieReceiptsPage(ttk.Frame):
    def __init__(self,parent,container):
        super().__init__(container)
        self.parent=parent
        self.summary=summary(parent.parser)
        self._create_ui()

    def _create_ui(self):
        s=self.summary
        ttk.Label(self,text='Zombie Skills / Level-Up Receipt Lab',style='Section.TLabel').pack(anchor='w',pady=(1,7))
        tk.Label(self,text=HELP,bg='#fffbeb',fg='#92400e',justify='left',anchor='w',wraplength=940,
                 font=('Segoe UI',10),padx=12,pady=10).pack(fill='x',pady=(0,10))
        stat=f"Purchased: {s['purchased_count']}     Shop catalogue: {s['known_shop_count']}     Highest purchased: {s['highest_purchased']}     Legendary purchased: {s['legendary_purchased']}"
        ttk.Label(self,text=stat,font=('Segoe UI',11,'bold')).pack(anchor='w',pady=(0,8))
        bar=ttk.Frame(self)
        bar.pack(fill='x',pady=(0,7))
        ttk.Label(bar,text='Find skill / ID:').pack(side='left',padx=(0,5))
        self.query=tk.StringVar()
        ttk.Entry(bar,textvariable=self.query,width=32).pack(side='left',padx=(0,10))
        ttk.Label(bar,text='Rarity:').pack(side='left')
        self.tier_filter=tk.StringVar(value='All')
        ttk.Combobox(bar,textvariable=self.tier_filter,state='readonly',width=15,
                     values=['All','Legendary','Epic','Rare','Uncommon','Common']).pack(side='left',padx=(5,10))
        self.found_count=tk.StringVar()
        ttk.Label(bar,textvariable=self.found_count).pack(side='right',padx=6)
        treeframe=ttk.Frame(self)
        treeframe.pack(fill='both',expand=True)
        self.tree=ttk.Treeview(treeframe,columns=('skill','tier','id'),show='headings',height=13)
        def sort_table(col):
            values=list(self.tree.get_children())
            values.sort(key=lambda i: self.tree.set(i,col).casefold(),reverse=getattr(self,'_sort_reverse',False))
            for index,i in enumerate(values):self.tree.move(i,'',index)
            self._sort_reverse=not getattr(self,'_sort_reverse',False)
        for key,label,width in [('skill','Zombie skill / receipt',380),('tier','Saved tier',125),('id','Actual receipt tag',425)]:
            self.tree.heading(key,text=label,command=lambda c=key:sort_table(c))
            self.tree.column(key,width=width,stretch=(key!='tier'))
        v=ttk.Scrollbar(treeframe,orient='vertical',command=self.tree.yview)
        h=ttk.Scrollbar(treeframe,orient='horizontal',command=self.tree.xview)
        self.tree.configure(yscrollcommand=v.set,xscrollcommand=h.set)
        v.pack(side='right',fill='y')
        h.pack(side='bottom',fill='x')
        self.tree.pack(side='left',fill='both',expand=True)
        entries=purchased_receipts(self.parent.parser)
        self.receipts=sorted(entries,key=lambda e:(-['Common','Uncommon','Rare','Epic','Legendary'].index(e['tier']),e['skill']))
        def reload(*_):
            query=self.query.get().strip().casefold()
            tier=self.tier_filter.get()
            self.tree.delete(*self.tree.get_children())
            n=0
            for e in self.receipts:
                if tier!='All' and e['tier']!=tier:continue
                if query and query not in (e['skill']+' '+e['tag']).casefold():continue
                self.tree.insert('','end',values=(e['skill'],e['tier'],e['tag']))
                n+=1
            self.found_count.set(f'{n} / {len(self.receipts)} purchased receipts')
        self.query.trace_add('write',reload)
        self.tier_filter.trace_add('write',reload)
        reload()
        def copy_selected(event=None):
            rows=self.tree.selection()
            if rows:
                self.tree.clipboard_clear()
                self.tree.clipboard_append('\n'.join('\t'.join(map(str,self.tree.item(i,'values'))) for i in rows))
            return 'break'
        self.tree.bind('<Control-c>',copy_selected)
        self.tree.bind('<Control-a>',lambda e:(self.tree.selection_set(self.tree.get_children()),'break')[1])
        opt=ttk.Frame(self)
        opt.pack(fill='x',pady=(11,5))
        ttk.Label(opt,text='Experimental filter:',font=('Segoe UI',10,'bold')).pack(side='left',padx=(0,8))
        self.mode=tk.StringVar(value='global_highest')
        radio=ttk.Combobox(opt,textvariable=self.mode,state='readonly',width=41,values=(
            'global_highest','per_skill_highest','legendary_only'))
        radio.pack(side='left',padx=(0,9))
        ttk.Button(opt,text='Preview',command=self.preview).pack(side='left',padx=3)
        ttk.Button(opt,text='Export separate .sav test copy',style='Accent.TButton',command=self.export_test).pack(side='left',padx=6)
        ttk.Button(opt,text='Export receipt CSV',command=self.export_audit).pack(side='right')
        ttk.Label(self,text='global_highest: only the five saved Epic receipts.  per_skill_highest: best owned tier for each of 20 families.  legendary_only: refuses if none owned.',
                  foreground='#64748b',wraplength=950).pack(anchor='w',pady=7)

    def preview(self):
        try:
            entries=purchased_receipts(self.parent.parser)
            from ..core.zombie_receipts_core import keep_entries
            selected=keep_entries(entries,self.mode.get())
            removed=[e for e in entries if e not in selected]
            messagebox.showinfo('Receipt filter preview — NOT a gameplay guarantee',
                f'Mode: {self.mode.get()}\n\nPurchased entries: {len(entries)} → {len(selected)}\nRemoved entries: {len(removed)}\n\n'
                'This changes only saved purchase records and may NOT change the three random options offered on level-up.\n'
                'It may also invalidate Bessie unlocks. You must test a copy.',parent=self)
        except Exception as ex:
            messagebox.showerror('Filter not available',str(ex),parent=self)

    def export_audit(self):
        name=filedialog.asksaveasfilename(title='Export Zombie receipts audit CSV',initialfile='Zombie_Receipts_Audit.csv',
            defaultextension='.csv',filetypes=[('CSV', '*.csv')],parent=self)
        if not name:return
        try:
            path=Path(name);require(path.resolve()!=self.parent.file.resolve(),'Do not overwrite loaded save')
            require(not path.exists(),'Target exists: choose a new file name')
            count=export_csv(path,self.parent.parser)
            messagebox.showinfo('Receipt audit',f'Exported {count} observed purchased receipts to\n{path}',parent=self)
        except Exception as ex:messagebox.showerror('Export failed',str(ex),parent=self)

    def export_test(self):
        if not messagebox.askyesno('EXPERIMENTAL — Confirm test copy',
            'This does NOT force Legendary offers; it removes lower-tier entries from the PURCHASED set.\n\n'
            'The game could ignore the change, restore the unlocks, or lose access to some Zombie Skills.\n\n'
            'Export a separate TEST file for manual testing? Your original save will not be modified.',parent=self):
            return
        try:
            # Incorporate other staged edits when present, then filter only purchased receipt records.
            raw=(self.parent._build_validated_save()
                 if (self.parent.changes or self.parent.added_tags or self.parent.gear_effect_plans)
                 else self.parent.raw)
            wr,plain,_=unwrap(raw)
            filtered,report=experimental_filter_purchased(plain,InnerParser(plain),self.mode.get())
            encrypted=wrap(wr,filtered)
            require(unwrap(encrypted)[1]==filtered,'Post-encryption verification failed')
        except Exception as ex:
            messagebox.showerror('Export blocked',str(ex),parent=self);return
        name=filedialog.asksaveasfilename(title='Export experimental receipt TEST save',
            initialfile=f'{self.parent.file.stem}_RECEIPT_{self.mode.get().upper()}_TEST.sav',
            initialdir=str(self.parent.file.parent),defaultextension='.sav',filetypes=[('Save (*.sav)','*.sav')],parent=self)
        if not name:return
        try:
            dest=Path(name)
            require(dest.resolve()!=self.parent.file.resolve(),'Refusing to replace your loaded game save')
            require(dest.suffix.lower()=='.sav','Test copy must be .sav')
            reportpath=dest.with_name(dest.stem+'_REPORT.json')
            require(not reportpath.exists(),'Report file already exists; choose a different output name')
            with dest.open('xb') as f:
                f.write(encrypted);f.flush();os.fsync(f.fileno())
            require(dest.read_bytes()==encrypted,'Exported copy differs from in-memory version')
            reportpath.write_text(json.dumps(report,indent=2),encoding='utf-8')
            messagebox.showinfo('Separate test copy exported',f'{dest}\n\nOriginal unchanged. To test, back up your live SlotData00.sav first, close the game, then manually replace it with this test file (renamed SlotData00.sav).\n\nDO NOT treat this as a working Legendary-only mod.',parent=self)
        except Exception as ex:messagebox.showerror('Export failed',str(ex),parent=self)
