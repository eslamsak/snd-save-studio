"""Fast, deliberately read-only completion auditing pane."""
import json
from tkinter import ttk, filedialog, messagebox
from ..core.completion_audit import inspect_progress

class CompletionAuditPage(ttk.Frame):
    def __init__(self, editor, parent):
        super().__init__(parent)
        self.editor=editor
        self.report=inspect_progress(editor.parser.nodes)
        ttk.Label(self,text='Completion Audit (read-only)',style='Section.TLabel').pack(anchor='w',pady=(4,8))
        ttk.Label(self,text='Observed progression records, NOT a verified 100% completion score. No save changes are made.',
                  style='Sub.TLabel').pack(anchor='w',pady=(0,12))
        top=ttk.Frame(self);top.pack(fill='x',pady=(0,6))
        ttk.Button(top,text='Export privacy-safe JSON',command=self.export).pack(side='right')
        tree=ttk.Treeview(self,columns=('section','fields','scalars','true','false','nonzero'),show='headings')
        for col,title,width in (('section','Progress section',270),('fields','Records',85),('scalars','Scalars',85),('true','True flags',85),('false','False flags',85),('nonzero','Nonzero numbers',150)):
            tree.heading(col,text=title);tree.column(col,width=width,stretch=col=='section')
        tree.pack(fill='both',expand=True)
        for name,d in self.report['sections'].items():
            tree.insert('','end',values=(name,d['fields'],d['scalar_fields'],d['true_flags'],d['false_flags'],d['numeric_nonzero']))
        ttk.Label(self,text='100% completion requires known game-wide totals and in-game validation; editing all booleans to True is unsafe.',
                  style='Sub.TLabel',wraplength=1000).pack(anchor='w',pady=(12,4))
    def export(self):
        path=filedialog.asksaveasfilename(parent=self,defaultextension='.json',initialfile='SND_Completion_Audit.json',filetypes=[('JSON report','*.json')])
        if not path:return
        try:
            with open(path,'w',encoding='utf-8') as f:json.dump(self.report,f,indent=2)
            messagebox.showinfo('Exported','Completion inventory exported. No save file was modified.',parent=self)
        except OSError as err:
            messagebox.showerror('Export failed',str(err),parent=self)
