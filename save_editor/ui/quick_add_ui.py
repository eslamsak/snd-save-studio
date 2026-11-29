"""Easy Add workshop. Private in-memory working copy and one verified export."""
from pathlib import Path
import re
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from ..core.quick_add import (organ_catalog, add_known_organs, receipt_catalog, add_known_receipts,
    gear_templates, gear_choices, recommended, create_gear, RARITIES)
from ..core.gear_rules_v27 import skill_kind
from ..core.snd_descriptions import effect_info
from ..core.save_compare import load_for_comparison
from ..core.snd_core import require, wrap
from ..core.safe_io import assert_source_unchanged, write_verified_new_copy

class QuickAddPage(ttk.Frame):
    def __init__(self,editor,parent):
        super().__init__(parent);self.editor=editor;self.working=editor.parser;self.reference=None
        self.pending=False;self.log=[];self.templates={};self.options={};self.labels={}
        self.status=tk.StringVar(value='Ready • changes are held in memory until you export.');self.reference_status=tk.StringVar(value='Built-in known catalog + your save. Optional reference expands choices.')
        # Persistent footer first: actions cannot scroll offscreen.
        foot=ttk.Frame(self,padding=(0,7));foot.pack(side='bottom',fill='x')
        ttk.Button(foot,text='Reset',command=self.reset).pack(side='left')
        ttk.Button(foot,text='Review additions',command=self.review).pack(side='left',padx=(5,0))
        ttk.Button(foot,text='SAVE NEW COPY',style='SafeCopy.TButton',command=self.export).pack(side='right')
        self.pending_text=tk.StringVar(value='No additions');ttk.Label(foot,textvariable=self.pending_text,style='Sub.TLabel').pack(side='left',padx=10)
        hero=tk.Frame(self,bg='#101929',padx=13,pady=6);hero.pack(fill='x',pady=(0,8))
        icon=editor._get_visual_icon('items',28)
        if icon:tk.Label(hero,image=icon,bg='#101929').pack(side='right',padx=(6,0))
        tk.Label(hero,text='QUICK ADD  /  LOOT WORKSHOP',bg='#101929',fg='#e9ff8b',font=('Segoe UI',16,'bold')).pack(side='left')
        tk.Label(hero,text='  •  Add → Save New Copy',bg='#101929',fg='#e4dcff',font=('Segoe UI',10)).pack(side='right',padx=5)
        refbar=ttk.Frame(self);refbar.pack(fill='x',pady=(0,5))
        ttk.Button(refbar,text='Load optional reference…',command=self.load_reference).pack(side='left')
        ttk.Label(refbar,textvariable=self.reference_status,wraplength=610,style='Sub.TLabel').pack(side='left',padx=8,fill='x',expand=True)
        st=ttk.Style(self);st.configure('Loot.TNotebook',background='#f5f6fb',borderwidth=0)
        st.configure('Loot.TNotebook.Tab',font=('Segoe UI',10,'bold'),padding=(12,5));st.map('Loot.TNotebook.Tab',background=[('selected','#762d85'),('!selected','#e9e2f0')],foreground=[('selected','#ffffff'),('!selected','#302238')])
        self.tabs=ttk.Notebook(self,style='Loot.TNotebook');self.tabs.pack(fill='both',expand=True)
        self.organ=ttk.Frame(self.tabs,padding=12);self.gear=ttk.Frame(self.tabs,padding=8);self.receipt=ttk.Frame(self.tabs,padding=12)
        for frame,label,asset in ((self.organ,'01  ORGANS','loot_organ'),(self.gear,'02  EQUIPMENT','loot_forge'),(self.receipt,'03  RECIPES','loot_recipe')):
            icon=editor._get_visual_icon(asset,28);self.tabs.add(frame,text=label,image=icon or '',compound='left')
        self.make_organ();self.make_gear();self.make_receipt()
        # Last action remains visible in the app status bar.
        self.refresh()
    @staticmethod
    def pretty(s):return re.sub(r'(?<=[a-z0-9])(?=[A-Z])',' ',s.replace('_',' '))
    @classmethod
    def organ_label(cls,tag):return ' • '.join(cls.pretty(t) for t in tag.split('.')[3:])
    @classmethod
    def receipt_label(cls,tag):
        parts=tag.split('.')[2:];return cls.pretty('.'.join(parts[:-1]))+' • '+parts[-1]
    def card(self,parent,title,subtitle,asset):
        card=tk.Frame(parent,bg='#27213b',padx=10,pady=6);card.pack(fill='x',pady=(0,10))
        im=self.editor._get_visual_icon(asset,64)
        if im:tk.Label(card,image=im,bg='#27213b').pack(side='left',padx=(0,10))
        tk.Label(card,text=title,bg='#27213b',fg='#e9ff8b',font=('Segoe UI',13,'bold')).pack(anchor='w')
        tk.Label(card,text=subtitle,bg='#27213b',fg='#f5e9ff',font=('Segoe UI',10),wraplength=575,justify='left').pack(anchor='w')
    def make_organ(self):
        self.card(self.organ,'Organs','Add 100 of every known missing organ, or select one. Owned amounts are untouched.','loot_organ')
        self.organ_count=tk.StringVar();ttk.Label(self.organ,textvariable=self.organ_count,style='Section.TLabel').pack(anchor='w',pady=8)
        self.org_all=ttk.Button(self.organ,text='ADD 100 OF ALL MISSING ORGANS',style='Accent.TButton',command=lambda:self.add_organs(True));self.org_all.pack(anchor='w',fill='x',pady=(0,12))
        ttk.Label(self.organ,text='Or add a single organ:').pack(anchor='w')
        self.organ_combo=ttk.Combobox(self.organ,state='readonly');self.organ_combo.pack(fill='x',pady=5)
        row=ttk.Frame(self.organ);row.pack(fill='x');ttk.Label(row,text='Quantity').pack(side='left');self.qty=tk.StringVar(value='100');ttk.Spinbox(row,from_=1,to=9999,textvariable=self.qty,width=8).pack(side='left',padx=8)
        self.org_one=ttk.Button(row,text='Add selected organ',command=lambda:self.add_organs(False));self.org_one.pack(side='right')
    def make_receipt(self):
        self.card(self.receipt,'Recipe / receipt unlocks','Add known missing purchased-receipt records. This does not guarantee recipe availability in-game.','loot_recipe')
        self.receipt_count=tk.StringVar();ttk.Label(self.receipt,textvariable=self.receipt_count,style='Section.TLabel').pack(anchor='w',pady=8)
        self.rec_all=ttk.Button(self.receipt,text='UNLOCK ALL KNOWN MISSING RECEIPTS (BETA)',style='Accent.TButton',command=lambda:self.add_receipts(True));self.rec_all.pack(fill='x',pady=(0,12))
        ttk.Label(self.receipt,text='Or select one missing receipt:').pack(anchor='w')
        self.receipt_combo=ttk.Combobox(self.receipt,state='readonly');self.receipt_combo.pack(fill='x',pady=5)
        self.rec_one=ttk.Button(self.receipt,text='Unlock selected receipt (beta)',command=lambda:self.add_receipts(False));self.rec_one.pack(anchor='e')
    def make_gear(self):
        ttk.Label(self.gear,text='EQUIPMENT FORGE • observed models only; unequipped on creation',style='Sub.TLabel').pack(anchor='w',pady=(0,4))
        # Footer is packed before flexible controls so the button remains accessible.
        bottom=ttk.Frame(self.gear);bottom.pack(side='bottom',fill='x',pady=(5,0));self.gear_note=tk.StringVar(value='Only observed combinations are shown.');ttk.Label(bottom,textvariable=self.gear_note,wraplength=350,style='Sub.TLabel').pack(side='left',fill='x',expand=True)
        self.gear_add=ttk.Button(bottom,text='ADD EQUIPMENT',style='Accent.TButton',command=self.add_gear);self.gear_add.pack(side='right')
        # Compact two-column controls. Keep all four effects and action visible on laptop screens.
        row=ttk.Frame(self.gear);row.pack(fill='x');row.columnconfigure(2,weight=1)
        self.slot=ttk.Combobox(row,state='readonly',width=13);self.rarity=ttk.Combobox(row,state='readonly',width=13);self.model=ttk.Combobox(row,state='readonly',width=25)
        for j,(label,widget) in enumerate((('Type',self.slot),('Rarity',self.rarity),('Equipment model',self.model))):
            ttk.Label(row,text=label).grid(row=0,column=j,sticky='w',padx=(0,6));widget.grid(row=1,column=j,sticky='ew',padx=(0,6))
        self.slot.bind('<<ComboboxSelected>>',lambda _:self.update_rarity());self.rarity.bind('<<ComboboxSelected>>',lambda _:self.update_models());self.model.bind('<<ComboboxSelected>>',lambda _:self.update_skills())
        modes=ttk.Frame(self.gear);modes.pack(fill='x',pady=6);self.mode=ttk.Combobox(modes,state='readonly',width=30,values=('4 passives','3 passives + auto','3 passives + native active'))
        self.mode.pack(side='left',padx=(0,5));self.mode.current(0);self.mode.bind('<<ComboboxSelected>>',lambda _:self.apply_preset());ttk.Button(modes,text='Recommend skills',command=self.apply_preset).pack(side='left')
        ttk.Label(modes,text='Level').pack(side='left',padx=(9,3));self.level=tk.StringVar(value='100');ttk.Spinbox(modes,from_=1,to=100,width=6,textvariable=self.level).pack(side='left')
        self.effects=[]
        skills=ttk.Frame(self.gear);skills.pack(fill='x',pady=2)
        for j in range(2):skills.columnconfigure(j,weight=1,uniform='skills')
        for i in range(4):
            r=ttk.Frame(skills);r.grid(row=i//2,column=i%2,sticky='ew',padx=(0,5),pady=2);ttk.Label(r,text=f'{i+1:02d}',width=3).pack(side='left');c=ttk.Combobox(r,state='readonly',width=18);c.pack(side='left',fill='x',expand=True);self.effects.append(c)
        self.rarity_badge=tk.Label(self.gear,text='',font=('Segoe UI',10,'bold'),padx=6,pady=0,anchor='w');self.rarity_badge.pack(fill='x',pady=(2,0))
    def set_combo(self,combo,values):
        previous=combo.get();combo.configure(values=values)
        if previous in values:combo.set(previous)
        else:combo.set(values[0] if values else '')
    def refresh(self):
        try:self.organ_tags=organ_catalog(self.working,self.reference)
        except Exception as e:self.organ_tags=[];self.status.set('Organs unavailable: '+str(e))
        self.organ_labels={self.organ_label(t):t for t in self.organ_tags};self.organ_count.set(f'{len(self.organ_tags)} known missing organs');self.set_combo(self.organ_combo,list(self.organ_labels))
        for b in (self.org_all,self.org_one):b.configure(state='normal' if self.organ_tags else 'disabled')
        try:self.receipt_tags=receipt_catalog(self.working,self.reference)
        except Exception as e:self.receipt_tags=[];self.status.set('Receipts unavailable: '+str(e))
        self.receipt_labels={self.receipt_label(t):t for t in self.receipt_tags};self.receipt_count.set(f'{len(self.receipt_tags)} known missing purchased receipts');self.set_combo(self.receipt_combo,list(self.receipt_labels))
        for b in (self.rec_all,self.rec_one):b.configure(state='normal' if self.receipt_tags else 'disabled')
        try:self.templates=gear_templates(self.working,self.reference)
        except Exception as e:self.templates={};self.status.set('Equipment unavailable: '+str(e))
        self.set_combo(self.slot,sorted({k[0] for k in self.templates}));self.update_rarity()
        self.pending_text.set(f'{len(self.log)} addition action(s)' if self.pending else 'No unsaved additions')
    def update_rarity(self):
        self.set_combo(self.rarity,[r for r in reversed(RARITIES) if any(k[:2]==(self.slot.get(),r) for k in self.templates)]);self.update_models()
    def update_models(self):
        self.models={f'{k[2].rsplit(".",1)[-1]} • {k[2]}':k for k in sorted(self.templates) if k[:2]==(self.slot.get(),self.rarity.get())}
        self.set_combo(self.model,list(self.models));self.update_skills()
    def update_skills(self):
        key=self.models.get(self.model.get());self.options=gear_choices(self.working,self.reference,self.templates[key]) if key else {}
        self.labels={}
        for k,v in self.options.items():
            label=f'{skill_kind(v[3])} • {effect_info(k[0])[0]}'
            if label in self.labels:label+=f' • {k[0].rsplit(".",1)[-1]} • {k[1].rsplit(".",1)[-1]}'
            if label in self.labels:label+=' • '+k[1]
            self.labels[label]=k
        rarity=self.rarity.get();colors={'Common':('#e5e7eb','#24252a'),'Uncommon':('#c3e9bb','#1a4524'),'Rare':('#c8e2ff','#173e71'),'Epic':('#e8c9fb','#562368'),'Legendary':('#ffe29b','#654000')}
        bg,fg=colors.get(rarity,('#e5e7eb','#24252a'));it=self.templates[key][1] if key else None
        sprite={'Head':'loot_head','Left arm':'loot_left','Right arm':'loot_right','Legs':'loot_legs','Funnel':'loot_funnel'}.get(self.slot.get(),'loot_forge')
        image=self.editor._get_visual_icon(sprite,28)
        self.rarity_badge.configure(bg=bg,fg=fg,image=image or '',compound='left',text=(f'{"★"*(RARITIES.index(rarity)+1)}  {rarity}  •  PWR {it["power"]}  •  Drop layer {it["layer"]}  •  Unequipped' if it else 'No observed template'))
        for c in self.effects:self.set_combo(c,sorted(self.labels))
        self.mode.set('3 passives + native active' if any(skill_kind(v[3])=='Active' for v in self.options.values()) else '4 passives');self.apply_preset()
        self.gear_add.configure(state='normal' if key else 'disabled')
    def apply_preset(self):
        mode={'4 passives':'Passive','3 passives + auto':'Auto','3 passives + native active':'Active'}.get(self.mode.get(),'Passive')
        pairs=recommended(self.options,mode);labels={k:label for label,k in self.labels.items()}
        for i,c in enumerate(self.effects):c.set(labels[pairs[i]] if i<len(pairs) else '')
        self.gear_note.set('Suggested build • four slots experimental.' if pairs else 'Not enough compatible skills; change model or load reference.')
    def load_reference(self):
        path=filedialog.askopenfilename(parent=self,title='Optional reference slot save',filetypes=[('Save file','*.sav')]);
        if not path:return
        try:
            r=load_for_comparison(path);require(r.header['class']==self.working.header['class'],'Reference must be same save class');self.reference=r
            self.reference_status.set('Reference loaded • compatible observed records only');self.refresh();self.editor.status_var.set(self.reference_status.get())
        except Exception as err:messagebox.showerror('Reference refused',str(err),parent=self)
    def commit(self,result,description):
        self.working=result;self.pending=True;self.log.append(description);self.refresh();self.status.set(description+' • Ready for more additions or Save New Copy.');self.editor.status_var.set(self.status.get());self.editor._update_badges()
    def add_organs(self,all_items):
        try:
            tags=self.organ_tags if all_items else [self.organ_labels[self.organ_combo.get()]];qty=100 if all_items else int(self.qty.get());self.commit(add_known_organs(self.working,tags,qty,self.reference),f'Added {len(tags)} missing organs × {qty}')
        except Exception as err:messagebox.showerror('Organ addition refused',str(err),parent=self)
    def add_receipts(self,all_items):
        try:
            tags=self.receipt_tags if all_items else [self.receipt_labels[self.receipt_combo.get()]]
            if not messagebox.askyesno('Experimental receipts',f'Add {len(tags)} known purchased-receipt records? In-game unlock behaviour is unverified.',parent=self):return
            self.commit(add_known_receipts(self.working,tags,self.reference),f'Added {len(tags)} receipt records')
        except Exception as err:messagebox.showerror('Receipt addition refused',str(err),parent=self)
    def add_gear(self):
        try:
            key=self.models.get(self.model.get());pairs=[self.labels.get(c.get()) for c in self.effects];require(all(pairs),'Choose four effects or a compatible preset')
            if not messagebox.askyesno('Experimental equipment','Add a new unequipped item using the full collected template and selected four effects? The game may not accept four skills or this combination.',parent=self):return
            self.commit(create_gear(self.working,self.reference,key,pairs,int(self.level.get())),f'Added {key[1]} {key[2].rsplit(".",1)[-1]}')
        except Exception as err:messagebox.showerror('Equipment creation refused',str(err),parent=self)
    def review(self):
        messagebox.showinfo('Workshop additions','\n'.join(self.log) if self.log else 'No additions yet.',parent=self)
    def reset(self):
        if self.pending and not messagebox.askyesno('Reset additions','Discard the current workshop changes?',parent=self):return
        self.working=self.editor.parser;self.pending=False;self.log=[];self.refresh();self.status.set('Workshop reset to loaded save.');self.editor.status_var.set(self.status.get());self.editor._update_badges()
    def export(self):
        try:
            require(self.pending,'Add at least one record first');e=self.editor;require(not(e.changes or e.added_tags or e.gear_effect_plans),'Export or discard regular staged edits first')
            dest=filedialog.asksaveasfilename(parent=self,initialdir=str(e.file.parent),initialfile=e.file.stem+'_LOOT_BETA.sav',defaultextension='.sav',filetypes=[('Save file','*.sav')]);
            if not dest:return
            require(Path(dest).resolve()!=e.file.resolve(),'Never overwrite original');assert_source_unchanged(e.file,e.source_hash);write_verified_new_copy(Path(dest),wrap(e.wrapper,self.working.b))
            self.pending=False;self.pending_text.set('Exported • original unchanged');self.status.set('Verified copy created. Back up originals and test in-game.');self.editor.status_var.set(self.status.get());self.editor._update_badges()
            if messagebox.askyesno('Saved verified copy','Original unchanged. Open the new copy in Save Studio now? Back up your saves before testing in-game.',parent=self):e.load(Path(dest))
        except Exception as err:messagebox.showerror('Export refused',str(err),parent=self)
