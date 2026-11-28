"""Paginated field index with staged, type-checked editing and explicit risk labels."""
import tkinter as tk
from tkinter import ttk,messagebox,filedialog
import csv
from ..core.field_atlas import field_status,section,validate_edit

class FieldAtlas(ttk.Frame):
    PAGE=100
    def __init__(self,editor,master):
        super().__init__(master);self.e=editor;self.p=editor.parser;self.page=0;self.pending=None;self.current=None
        self.rows=[(n,section(n),field_status(n),f'{n.path} {n.value} {n.type}'.casefold()) for n in self.p.nodes]
        self._filter_cache_key=None;self.filtered=[]
        self.q=tk.StringVar();self.group=tk.StringVar(value='All sections');self.risk=tk.StringVar(value='All scalar fields');self.val=tk.StringVar();self.detail=tk.StringVar(value='Select a field to inspect its exact path and risk.');self.count=tk.StringVar()
        head=ttk.Frame(self);head.pack(fill='x',pady=(0,8));ttk.Label(head,text='Field Atlas',style='Section.TLabel').pack(side='left')
        for label,cmd in [('Compare saves',editor.compare_saves),('Export CSV',self.export),('Export GVAS',editor.export_gvas)]:ttk.Button(head,text=label,command=cmd).pack(side='right',padx=3)
        ttk.Label(self,text='Every parsed property • search full paths and values • structural fields remain locked',style='Sub.TLabel').pack(anchor='w',pady=(0,8))
        f=ttk.Frame(self);f.pack(fill='x',pady=(0,8));f.columnconfigure(0,weight=1)
        self.search=ttk.Entry(f,textvariable=self.q);self.search_entry=self.search;self.search.grid(row=0,column=0,sticky='ew',padx=(0,6))
        ttk.Combobox(f,textvariable=self.group,values=['All sections']+sorted({r[1] for r in self.rows}),state='readonly',width=26).grid(row=0,column=1,padx=3)
        ttk.Combobox(f,textvariable=self.risk,values=['All scalar fields','All parsed fields']+sorted({r[2] for r in self.rows}),state='readonly',width=25).grid(row=0,column=2,padx=3)
        self.tree=ttk.Treeview(self,columns=('path','value','status','staged'),show='headings',selectmode='browse')
        for k,l,w in [('path','Property path',490),('value','Saved value',145),('status','Edit classification',150),('staged','Staged',100)]:self.tree.heading(k,text=l);self.tree.column(k,width=w,minwidth=65,stretch=k=='path')
        wrap=ttk.Frame(self);wrap.pack(fill='both',expand=True);self.tree.pack(in_=wrap,side='left',fill='both',expand=True);sc=ttk.Scrollbar(wrap,command=self.tree.yview);sc.pack(side='right',fill='y');self.tree.configure(yscrollcommand=sc.set)
        self.tree.tag_configure('staged',background='#f8e5b8');self.tree.bind('<<TreeviewSelect>>',self.select)
        nav=ttk.Frame(self);nav.pack(fill='x',pady=5);ttk.Button(nav,text='Previous',command=lambda:self.turn(-1)).pack(side='left');ttk.Button(nav,text='Next',command=lambda:self.turn(1)).pack(side='left',padx=4);ttk.Label(nav,textvariable=self.count,style='Sub.TLabel').pack(side='right')
        ed=ttk.LabelFrame(self,text='Inspect / stage a field',padding=10);ed.pack(fill='x');ttk.Label(ed,textvariable=self.detail,wraplength=850,justify='left').pack(anchor='w',pady=(0,6))
        line=ttk.Frame(ed);line.pack(fill='x');ttk.Entry(line,textvariable=self.val,width=28).pack(side='left',padx=(0,5));ttk.Button(line,text='Stage value',style='Accent.TButton',command=self.stage).pack(side='left');ttk.Button(line,text='Undo field',command=self.undo).pack(side='left',padx=5);ttk.Checkbutton(line,text='Allow identifier replacements (advanced)',variable=editor.allow_protected_var).pack(side='left',padx=5)
        for v in (self.q,self.group,self.risk):v.trace_add('write',self.changed)
        self.refresh()
    def changed(self,*_):
        if self.pending:self.after_cancel(self.pending)
        self.page=0;self.pending=self.after(140,self.refresh)
    def refresh(self):
        self.pending=None;q=self.q.get().strip().casefold();g=self.group.get();r=self.risk.get()
        key=(q,g,r)
        if key!=self._filter_cache_key:
            self.filtered=[i for i,(n,sec,st,search) in enumerate(self.rows) if (not q or q in search) and (g=='All sections' or sec==g) and (r=='All parsed fields' or (r=='All scalar fields' and n.editable) or r==st)]
            self._filter_cache_key=key
        self.page=min(self.page,max(0,(len(self.filtered)-1)//self.PAGE));self.tree.delete(*self.tree.get_children());self.current=None;self.detail.set('Select a field to inspect its exact path and risk.');self.val.set('')
        for i in self.filtered[self.page*self.PAGE:(self.page+1)*self.PAGE]:
            n,sec,st,_=self.rows[i];v=n.value if n.value is not None else f"({n.meta.get('count','structure')})";self.tree.insert('','end',iid=str(i),values=(n.path,str(v)[:180],st,self.e.changes.get(n.path,'—')),tags=('staged',) if n.path in self.e.changes else ())
        self.count.set(f'{len(self.filtered):,} matches • page {self.page+1}/{max(1,(len(self.filtered)+self.PAGE-1)//self.PAGE)}')
    def turn(self,d):self.page=max(0,self.page+d);self.refresh()
    def select(self,*_):
        ids=self.tree.selection()
        if not ids:return
        n,sec,st,_=self.rows[int(ids[0])];self.current=n;self.val.set(str(self.e.changes.get(n.path,n.value)) if n.value is not None else '')
        self.detail.set(f'{n.path}\n{n.type} • {st} • offset 0x{n.start:X} • {n.size} bytes. Historical/experimental fields may have no effect on live gameplay.')
    def stage(self):
        n=self.current
        if not n:return
        try:
            v=validate_edit(n,self.val.get(),self.e.allow_protected_var.get());st=field_status(n)
            if st in ('Experimental scalar','Historical record','Protected identifier','Setting / range unverified') and not messagebox.askyesno('Advanced edit',f'{st}: gameplay effect or valid range not fully established. Stage this value?',parent=self):return
            if v==n.value:self.e.changes.pop(n.path,None)
            else:self.e.changes[n.path]=v
            self.e._update_badges();self.e.status_var.set('Staged '+n.path);self.refresh()
        except Exception as err:self.e.alert(err)
    def undo(self):
        if self.current:self.e.changes.pop(self.current.path,None);self.e._update_badges();self.refresh()
    def export(self):
        path=filedialog.asksaveasfilename(parent=self,defaultextension='.csv',filetypes=[('CSV','*.csv')])
        if not path:return
        with open(path,'w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f);w.writerow(['path','type','section','classification','saved_value','staged_value'])
            for i in self.filtered:
                n,sec,st,_=self.rows[i];w.writerow([n.path,n.type,sec,st,n.value,self.e.changes.get(n.path,'')])
    def destroy(self):
        if self.pending:
            try:self.after_cancel(self.pending)
            except tk.TclError:pass
        super().destroy()
