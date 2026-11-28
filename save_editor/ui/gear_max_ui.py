"""Responsive, paginated multi-select equipment upgrade workspace."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox
from dataclasses import replace
from ..core.gear_effects_lab import inventory, get_effect_specs, BASE
from ..core.gear_max import plan_max, CAP, target_level
from ..core.gear_rules_v27 import skill_kind
from ..core.snd_descriptions import effect_info, condition_info

class GearMaxPage(ttk.Frame):
    PAGE=80
    def __init__(self,editor,master):
        super().__init__(master); self.editor=editor; self.parser=editor.parser
        self.items=inventory(self.parser); self.base_specs={g['index']:get_effect_specs(self.parser,g['index']) for g in self.items}; self.page=0; self.sort='index'; self.reverse=False; self.pending=None
        self.query=tk.StringVar(); self.slot=tk.StringVar(value='All slots'); self.rarity=tk.StringVar(value='All rarities'); self.state=tk.StringVar(value='All equipment'); self.kind=tk.StringVar(value='All effects'); self.status=tk.StringVar(); self.detail=tk.StringVar(value='Select equipment to inspect its existing skills.'); self.selected=set(); self.rebuilding=False
        hero=tk.Frame(self,bg='#191321',padx=13,pady=9); hero.pack(fill='x',pady=(0,9))
        try:
            self.art=tk.PhotoImage(file=str(Path(__file__).resolve().parents[1]/'data'/'snd_game_banner.png'))
            tk.Label(hero,image=self.art,bg='#191321',bd=0).pack(side='right',padx=(10,0))
        except tk.TclError: pass
        tk.Label(hero,text='OT  /  GEAR MAX',bg='#191321',fg='#f6d8ff',font=('Segoe UI',19,'bold')).pack(anchor='w')
        tk.Label(hero,text='Upgrade existing equipment skills • keep your builds intact',bg='#191321',fg='#eeb7da',font=('Segoe UI',10)).pack(anchor='w',pady=(5,0))
        tk.Label(hero,text='100 = saved level ceiling, not a verified effect-strength cap',bg='#191321',fg='#d6bfd4',font=('Segoe UI',9)).pack(anchor='w')
        bar=ttk.Frame(self); bar.pack(fill='x',pady=(0,8))
        ttk.Button(bar,text='MAX ALL EQUIPMENT SKILLS',style='Accent.TButton',command=lambda:self.stage('all')).pack(side='left',padx=(0,6))
        ttk.Button(bar,text='Max selected',command=lambda:self.stage('selected')).pack(side='left',padx=3)
        ttk.Button(bar,text='Max filtered',command=lambda:self.stage('filtered')).pack(side='left',padx=3)
        ttk.Button(bar,text='Custom gear…',command=lambda:editor.switch_tab('OT Equipment Studio')).pack(side='right')
        ttk.Button(bar,text='Effects library',command=lambda:editor.switch_tab('Effects Library')).pack(side='right',padx=4)
        filters=ttk.Frame(self);filters.pack(fill='x',pady=(0,7)); filters.columnconfigure(0,weight=1)
        ttk.Entry(filters,textvariable=self.query).grid(row=0,column=0,sticky='ew',padx=(0,6))
        for i,(var,vals,w) in enumerate([(self.slot,['All slots','Head','Left arm','Right arm','Legs'],13),(self.rarity,['All rarities','Common','Uncommon','Rare','Epic','Legendary'],14),(self.state,['All equipment','Equipped','Not equipped','Needs max','Already max'],15),(self.kind,['All effects','Passive','Conditional','Auto','Active'],13)],1):
            ttk.Combobox(filters,textvariable=var,values=vals,state='readonly',width=w).grid(row=0,column=i,padx=2)
        ttk.Label(self,text='Search item, effect or internal tag. Ctrl/Shift multi-select; selections persist across pages. Changing filters clears selection.',style='Sub.TLabel').pack(anchor='w',pady=(0,5))
        pane=ttk.Panedwindow(self,orient='horizontal');pane.pack(fill='both',expand=True)
        left=ttk.Frame(pane);right=ttk.Frame(pane,padding=(9,0,0,0));pane.add(left,weight=5);pane.add(right,weight=3)
        cols=('item','slot','rarity','power','level','equipped'); self.tree=ttk.Treeview(left,columns=cols,show='headings',selectmode='extended',height=14)
        for k,label,w in zip(cols,('Equipment','Slot','Rarity','PWR','Needs max','Equipped'),(180,85,82,58,85,76)):
            self.tree.heading(k,text=label,command=lambda k=k:self.set_sort(k));self.tree.column(k,width=w,minwidth=45,stretch=k=='item')
        scroll=ttk.Scrollbar(left,orient='vertical',command=self.tree.yview);self.tree.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');self.tree.pack(fill='both',expand=True)
        for rar,c in {'Legendary':'#a05c06','Epic':'#7c3aed','Rare':'#1d4ed8','Uncommon':'#167047','Common':'#42566d'}.items():self.tree.tag_configure(rar,foreground=c)
        self.tree.bind('<<TreeviewSelect>>',self.on_select);self.tree.bind('<Control-a>',lambda e:(self.select_page(),'break')[1])
        ttk.Label(right,text='EXISTING SKILLS',style='Section.TLabel').pack(anchor='w');ttk.Label(right,textvariable=self.detail,wraplength=330,justify='left').pack(anchor='w',pady=6)
        self.effects=ttk.Treeview(right,columns=('skill','level','target'),show='headings',height=10)
        for k,l,w in [('skill','Skill',165),('level','Current',62),('target','Target',62)]:self.effects.heading(k,text=l);self.effects.column(k,width=w,stretch=k=='skill')
        self.effects.pack(fill='both',expand=True);self.effects.bind('<<TreeviewSelect>>',self.effect_selected)
        self.effect_details=tk.StringVar(value='Select a skill to view its trigger and description.');ttk.Label(right,textvariable=self.effect_details,wraplength=330,justify='left',style='Sub.TLabel').pack(anchor='w',pady=6,side='bottom',before=self.effects)
        foot=ttk.Frame(self);foot.pack(fill='x',pady=(7,0),side='bottom',before=pane)
        ttk.Button(foot,text='← Prev',command=lambda:self.turn(-1)).pack(side='left');ttk.Button(foot,text='Next →',command=lambda:self.turn(1)).pack(side='left',padx=4)
        ttk.Button(foot,text='Select page',command=self.select_page).pack(side='left',padx=4);ttk.Button(foot,text='Clear selection',command=self.clear_selection).pack(side='left',padx=4)
        ttk.Label(foot,textvariable=self.status,style='Sub.TLabel').pack(side='right')
        self.search_index={g['index']:' '.join([g['name'],g['tag'],g['slot'],g['rarity']]+[e['identifier']+' '+e['name'] for e in g['effects']]).casefold() for g in self.items}
        for v in (self.query,self.slot,self.rarity,self.state,self.kind):v.trace_add('write',self.filter_changed)
        self.refresh()
    def specs(self,ix):
        if ix in self.editor.gear_effect_plans:return self.editor.gear_effect_plans[ix]
        return [replace(s,level=self.editor.changes.get(f"{BASE}[{ix}].EffectSlots[{self.items[ix]['effects'][j]['index']}].EffectLevel",s.level)) for j,s in enumerate(self.base_specs[ix])]
    def filter_changed(self,*_):
        if self.pending:self.after_cancel(self.pending)
        self.selected.clear();self.page=0;self.pending=self.after(150,self.refresh)
    def set_sort(self,k):
        self.reverse=not self.reverse if self.sort==k else False;self.sort=k;self.page=0;self.refresh()
    def refresh(self):
        if self.pending is not None:self.selected.clear()
        self.pending=None; q=self.query.get().casefold().strip(); rows=[]
        for g in self.items:
            ix=g['index'];specs=self.specs(ix);n=sum(target_level(s)!=s.level for s in specs)
            if q and q not in self.search_index[ix] and not any(q in s.identifier.casefold() for s in specs):continue
            if self.slot.get()!='All slots' and g['slot']!=self.slot.get():continue
            if self.rarity.get()!='All rarities' and g['rarity']!=self.rarity.get():continue
            if self.state.get()=='Equipped' and not g['equipped']:continue
            if self.state.get()=='Not equipped' and g['equipped']:continue
            if self.state.get()=='Needs max' and not n:continue
            if self.state.get()=='Already max' and n:continue
            if self.kind.get()!='All effects' and not any(skill_kind(s)==self.kind.get() for s in specs):continue
            rows.append((g,n))
        key={'index':lambda x:x[0]['index'],'item':lambda x:x[0]['name'].casefold(),'slot':lambda x:x[0]['slot'],'rarity':lambda x:['Common','Uncommon','Rare','Epic','Legendary'].index(x[0]['rarity']) if x[0]['rarity'] in ['Common','Uncommon','Rare','Epic','Legendary'] else -1,'power':lambda x:x[0]['power'] or 0,'level':lambda x:x[1],'equipped':lambda x:x[0]['equipped']}[self.sort]
        rows.sort(key=key,reverse=self.reverse);self.filtered=rows; self.page=min(self.page,max(0,(len(rows)-1)//self.PAGE)); self.visible=rows[self.page*self.PAGE:(self.page+1)*self.PAGE]
        self.rebuilding=True; self.tree.delete(*self.tree.get_children()); self.effects.delete(*self.effects.get_children());self.detail.set('Select equipment to inspect its existing skills.');self.effect_details.set('Select a skill to view its trigger and description.')
        for g,n in self.visible:
            self.tree.insert('','end',iid=str(g['index']),values=(g['name'],g['slot'],g['rarity'],g['power'],n,'Yes' if g['equipped'] else '—'),tags=(g['rarity'],))
        self.tree.selection_set([str(g['index']) for g,n in self.visible if g['index'] in self.selected]);self.rebuilding=False;self.update_status()
    def update_status(self):self.status.set(f'{len(self.filtered)}/{len(self.items)} items · page {self.page+1}/{max(1,(len(self.filtered)+self.PAGE-1)//self.PAGE)} · {len(self.selected)} selected')
    def on_select(self,_=None):
        if self.rebuilding or self.pending is not None:return
        self.selected.difference_update(g['index'] for g,n in self.visible); self.selected.update(int(i) for i in self.tree.selection());self.update_status(); ids=self.tree.selection();self.effects.delete(*self.effects.get_children())
        if not ids:self.detail.set('Select equipment to inspect its existing skills.');return
        ix=int(ids[0]);g=self.items[ix];self.inspected=self.specs(ix);self.detail.set(f'{g["name"]} • {g["rarity"]} • PWR {g["power"]}\n{len(self.inspected)} existing skills; {len(self.selected)} items selected')
        for j,s in enumerate(self.inspected):self.effects.insert('','end',iid=str(j),values=(effect_info(s.identifier)[0],s.level,target_level(s)))
    def effect_selected(self,_=None):
        ids=self.effects.selection()
        if ids:
            s=self.inspected[int(ids[0])];info=effect_info(s.identifier);self.effect_details.set(f'{info[0]} • {skill_kind(s)}\n{condition_info(s.trigger)[0]}\n{info[1]}\n{info[2]}')
    def turn(self,d):self.page=max(0,min(self.page+d,max(0,(len(self.filtered)-1)//self.PAGE)));self.refresh()
    def select_page(self):self.tree.selection_set(self.tree.get_children());self.on_select()
    def clear_selection(self):self.selected.clear();self.tree.selection_remove(self.tree.selection());self.on_select()
    def stage(self,scope):
        if self.pending is not None:
            self.after_cancel(self.pending);self.refresh()
        ids=range(len(self.items)) if scope=='all' else self.selected if scope=='selected' else [g['index'] for g,n in self.filtered]
        try:
            upd,plans,c=plan_max(self.parser,ids,self.editor.changes,self.editor.gear_effect_plans)
            if not c['changed']:messagebox.showinfo('Gear Max','No scalable effect levels need changing in this scope.',parent=self);return
            if not messagebox.askyesno('Stage maximum saved effect levels',f"{c['changed']} existing effect levels on {c['items']} items → {CAP}.\nPreserve {c['fixed']} negative sentinel and {c['active']} active effects; no IDs, rarity or power changed.\n\nThis is the observed saved-level ceiling, not a proven gameplay maximum. Stage changes?",parent=self):return
            self.editor.changes.update(upd);self.editor.gear_effect_plans.update(plans);self.editor._update_badges();self.editor.status_var.set(f"Staged {c['changed']} skill levels across {c['items']} items. Review & Save to export.");self.refresh()
        except Exception as e:self.editor.alert(e)
    def destroy(self):
        if self.pending:
            try:self.after_cancel(self.pending)
            except tk.TclError:pass
        super().destroy()
