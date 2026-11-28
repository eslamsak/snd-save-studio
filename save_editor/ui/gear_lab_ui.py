"""v2.8 Equipment Studio — staged-only editing; explicit reversible experiments.

Four PASSIVE effects maximum. Auto / conditional / active records are separate.
All choice IDs come from the opened save. The runtime may reject extra records.
"""
from __future__ import annotations
import csv
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from ..core.snd_core import SaveError
from ..core.snd_descriptions import effect_info, condition_info
from ..core.gear_effects_lab import EffectSpec, inventory, get_effect_specs, observed_effects
from ..core.gear_rules_v27 import (MAX_PASSIVE, MAX_SERIALIZED_EFFECTS, ACTIVE_TO_MODEL,
    skill_kind, count_kinds, passive_budget, token, enumerate_auto_templates, native_action,
    validate_plan, describe_plan)

KIND_ORDER={'Passive':0,'Auto':1,'Conditional':2,'Active':3}


def readable(spec): return effect_info(spec.identifier)[0]

def _table(parent, cols, *, height=10, selectmode='browse'):
    frame=ttk.Frame(parent)
    tree=ttk.Treeview(frame,columns=tuple(c[0] for c in cols),show='headings',
                      height=height,selectmode=selectmode,style='Reference.Treeview')
    for key,title,width in cols:
        tree.heading(key,text=title)
        tree.column(key,width=width,minwidth=55,stretch=key in ('name','effect','trigger'),anchor='w')
    sy=ttk.Scrollbar(frame,orient='vertical',command=tree.yview)
    sx=ttk.Scrollbar(frame,orient='horizontal',command=tree.xview)
    tree.configure(yscrollcommand=sy.set,xscrollcommand=sx.set)
    sy.pack(side='right',fill='y');sx.pack(side='bottom',fill='x')
    tree.pack(side='left',fill='both',expand=True)
    for tag,bg in [('even','#ffffff'),('odd','#f1f5f9'),('danger','#fff2e5'),('experimental','#eaf2ff')]:
        tree.tag_configure(tag,background=bg)
    return frame,tree


class GearLabPage(ttk.Frame):
    def __init__(self,editor,master,initial_effect=None):
        super().__init__(master)
        self.editor=editor;self.parser=editor.parser
        self.items=inventory(self.parser)
        self.by_index={g['index']:g for g in self.items}
        self.known=observed_effects(self.parser)
        self.all_options=[]
        for (eid,trig),v in self.known.items():
            s=v['spec'];kind=skill_kind(s)
            self.all_options.append((kind,effect_info(eid)[0],condition_info(trig)[0],(eid,trig),s))
        self.all_options.sort(key=lambda v:(KIND_ORDER[v[0]],v[1],v[2]))
        self.option_lookup={}
        self.selected_gear=None;self.selected_slot=None
        self.search=tk.StringVar();self.rarity=tk.StringVar(value='Any rarity')
        self.gear_slot=tk.StringVar(value='Any slot');self.equipped_only=tk.BooleanVar(value=False)
        self.gear_count=tk.StringVar();self.gear_title=tk.StringVar(value='Select an equipment piece')
        self.gear_subtitle=tk.StringVar(value='')
        self.summary=tk.StringVar(value='No equipment selected')
        self.detail=tk.StringVar(value='Select an effect for a description and activation condition.')
        self.status=tk.StringVar(value='No changes written. Stage an edit, then use Review & Save.')
        self.effect_kind=tk.StringVar(value='All effect types')
        self.effect_select=tk.StringVar();self.effect_level=tk.StringVar(value='100')
        self.cross_slot=tk.BooleanVar(value=False)
        self._sort_col='index';self._sort_reverse=False
        self._filter_after=None
        self._draw()
        if initial_effect:
            for label,record in self.option_lookup.items():
                if record[:2]==initial_effect:
                    self.effect_select.set(label);break
        if self.items:
            pref=next((it['index'] for it in self.items if it['equipped']),self.items[0]['index'])
            self._select_index(pref)

    def _draw(self):
        h=tk.Frame(self,bg='#101c33',padx=17,pady=11)
        h.pack(fill='x',pady=(0,9))
        tk.Label(h,text='OT EQUIPMENT STUDIO',bg='#101c33',fg='#ffffff',
                 font=('Segoe UI',16,'bold')).pack(anchor='w')
        tk.Label(h,text='4 passive buffs (conditional included)  •  auto skills separate  •  active actions model-restricted',
                 bg='#101c33',fg='#bcd5ed',font=('Segoe UI',10)).pack(anchor='w',pady=(3,0))
        policy=ttk.Frame(self);policy.pack(fill='x',pady=(0,8))
        for label,value in [('PASSIVE BUDGET','4 including conditional'),('AUTO SKILLS','Separate / experimental'),
                            ('ACTIVE ACTIONS','Left arm / correct model'),('EXPORT','Preview and back up')]:
            pane=tk.Frame(policy,bg='#ffffff',highlightbackground='#d8e2ef',highlightthickness=1,padx=10,pady=7)
            pane.pack(side='left',fill='x',expand=True,padx=(0,7))
            tk.Label(pane,text=label,bg='#ffffff',fg='#64748b',font=('Segoe UI',8,'bold')).pack(anchor='w')
            tk.Label(pane,text=value,bg='#ffffff',fg='#12315a',font=('Segoe UI',10,'bold')).pack(anchor='w')

        # Left = owned equipment, right = effect stack. Both responsive and scrollable.
        # Grid reserves bottom controls even when the two equipment tables grow.
        # A single pack(expand=True) here used to starve the Notebook below.
        layout=ttk.Frame(self);layout.pack(fill='both',expand=True)
        layout.columnconfigure(0,weight=1)
        layout.rowconfigure(0,weight=1,minsize=145)
        layout.rowconfigure(1,weight=0,minsize=158)
        area=ttk.Panedwindow(layout,orient='horizontal')
        area.grid(row=0,column=0,sticky='nsew')
        left=ttk.Frame(area,padding=(1,1,8,1));right=ttk.Frame(area,padding=(8,1,1,1))
        area.add(left,weight=5);area.add(right,weight=6)
        ttk.Label(left,text='1   OWNED EQUIPMENT',style='Section.TLabel').pack(anchor='w',pady=(0,5))
        row=ttk.Frame(left);row.pack(fill='x',pady=(0,4))
        ttk.Label(row,text='Search').pack(side='left',padx=(0,5))
        self.search_entry=ttk.Entry(row,textvariable=self.search,width=27)
        self.search_entry.pack(side='left',fill='x',expand=True)
        ttk.Button(row,text='Clear',command=lambda:self.search.set('')).pack(side='left',padx=(5,0))
        filters=ttk.Frame(left);filters.pack(fill='x',pady=(0,5))
        ttk.Combobox(filters,textvariable=self.gear_slot,state='readonly',width=12,
                     values=('Any slot','Head','Left arm','Right arm','Legs')).pack(side='left',padx=(0,5))
        ttk.Combobox(filters,textvariable=self.rarity,state='readonly',width=13,
                     values=('Any rarity','Legendary','Epic','Rare','Uncommon','Common')).pack(side='left',padx=(0,5))
        ttk.Checkbutton(filters,text='Equipped',variable=self.equipped_only).pack(side='left')
        ttk.Label(left,textvariable=self.gear_count,style='Sub.TLabel').pack(anchor='w',pady=(0,4))
        wrap,self.gear_tree=_table(left,[('index','#',46),('slot','Slot',79),('name','Model',145),
                                         ('rarity','Rarity',94),('passives','P',38),('autos','Auto',48),
                                         ('actives','Active',53)],height=6)
        wrap.pack(fill='both',expand=True)
        for key,title in [('index','#'),('slot','Slot'),('name','Model'),('rarity','Rarity'),
                          ('passives','Passives'),('autos','Autos'),('actives','Actions')]:
            self.gear_tree.heading(key,text=title,command=lambda k=key:self._sort_gear(k))
        self.gear_tree.bind('<<TreeviewSelect>>',self._on_gear_selected)
        self.gear_tree.bind('<Control-f>',lambda e:(self.search_entry.focus_set(),'break')[1])
        self.gear_tree.bind('<Control-c>',self._copy_gear)
        self.search.trace_add('write',self._schedule_gear_filter)
        for variable in (self.gear_slot,self.rarity,self.equipped_only):
            variable.trace_add('write',lambda *_:self._refresh_gear())
        self.bind('<Destroy>',self._cancel_gear_filter,add='+')

        ttk.Label(right,text='2   EFFECT STACK',style='Section.TLabel').pack(anchor='w',pady=(0,5))
        ttk.Label(right,textvariable=self.gear_title,font=('Segoe UI',11,'bold')).pack(anchor='w')
        ttk.Label(right,textvariable=self.gear_subtitle,style='Sub.TLabel',wraplength=500).pack(anchor='w',pady=(1,5))
        ttk.Label(right,textvariable=self.summary,font=('Segoe UI',10,'bold'),foreground='#0b5480').pack(anchor='w',pady=(0,5))
        editrow=ttk.Frame(right);editrow.pack(fill='x',pady=(0,5))
        ttk.Button(editrow,text='Remove selected',command=self.remove_selected).pack(side='left',padx=(0,5))
        ttk.Button(editrow,text='Move up',command=lambda:self._reorder(-1)).pack(side='left',padx=3)
        ttk.Button(editrow,text='Move down',command=lambda:self._reorder(1)).pack(side='left',padx=3)
        ttk.Button(editrow,text='Undo item',command=self.undo_gear).pack(side='right',padx=3)

        detail=tk.Frame(right,bg='#e8f0fa',padx=9,pady=5)
        detail.pack(fill='x',pady=(0,5))
        tk.Label(detail,textvariable=self.detail,bg='#e8f0fa',fg='#1d3556',
                 justify='left',anchor='w',height=2,wraplength=525).pack(side='left',fill='x',expand=True)
        ttk.Button(detail,text='Details…',command=lambda:messagebox.showinfo(
                   'Effect details',self.detail.get(),parent=self)).pack(side='right',padx=(6,0))
        wrap,self.effects_tree=_table(right,[('order','#',40),('kind','Type',87),('effect','Effect / action',175),
                                            ('level','Lvl',48),('trigger','Activation / condition',200)],height=5)
        wrap.pack(fill='both',expand=True)
        self.effects_tree.bind('<<TreeviewSelect>>',self._on_effect_selected)
        self.effects_tree.bind('<Delete>',lambda e:(self.remove_selected(),'break')[1])
        self.effects_tree.bind('<Control-c>',self._copy_effects)
        # Reserve real height for the editor: Tk Notebook otherwise under-measures
        # the controls and clips Add / Replace buttons at standard Windows sizes.
        lower=ttk.Notebook(layout,height=154)
        self.lower_notebook=lower
        lower.grid(row=1,column=0,sticky='ew',pady=(7,0))
        edit_page=ttk.Frame(lower,padding=5);experiment_page=ttk.Frame(lower,padding=5)
        lower.add(edit_page,text='   Add / replace effects   ')
        lower.add(experiment_page,text='   Experimental combinations & export   ')
        builder=ttk.LabelFrame(edit_page,text='3   ADD EFFECT — select a type, template and level',padding=8)
        builder.pack(fill='x')
        ln=ttk.Frame(builder);ln.pack(fill='x')
        ttk.Label(ln,text='Type').pack(side='left',padx=(0,5))
        self.kind_box=ttk.Combobox(ln,textvariable=self.effect_kind,state='readonly',width=17,
            values=('All effect types','Passive','Auto','Conditional','Active'))
        self.kind_box.pack(side='left',padx=(0,12))
        ttk.Label(ln,text='Existing game template').pack(side='left',padx=(0,5))
        self.effect_box=ttk.Combobox(ln,textvariable=self.effect_select,state='readonly',width=51)
        self.effect_box.pack(side='left',fill='x',expand=True,padx=(0,10))
        ttk.Label(ln,text='Level').pack(side='left',padx=(0,5))
        ttk.Entry(ln,textvariable=self.effect_level,width=5).pack(side='left')
        self.kind_box.bind('<<ComboboxSelected>>',lambda _:self._refresh_effect_options())
        self.effect_box.bind('<<ComboboxSelected>>',self._on_choice)
        row=ttk.Frame(builder);row.pack(fill='x',pady=(7,0))
        ttk.Button(row,text='+  Add effect',style='Accent.TButton',command=self.add_slot).pack(side='left',padx=(0,7))
        ttk.Button(row,text='Replace selected',command=self.replace_slot).pack(side='left',padx=(0,7))
        ttk.Button(row,text='Trim to 4 passives',command=self.normalize_passives).pack(side='left',padx=(0,12))
        ttk.Checkbutton(row,text='Show cross-slot auto templates (EXPERIMENTAL)',variable=self.cross_slot,
                        command=self._refresh_effect_options).pack(side='left')
        ttk.Button(row,text='← Gear Max',command=lambda:self.editor.switch_tab('Gear Max')).pack(side='right')
        ttk.Button(row,text='Effects library',command=lambda:self.editor.switch_tab('Effects Library')).pack(side='right',padx=4)

        experiment=ttk.LabelFrame(experiment_page,text='4   CONTROLLED EXPERIMENTS — save not written until Review & Save',padding=8)
        experiment.pack(fill='x')
        r=ttk.Frame(experiment);r.pack(fill='x')
        ttk.Button(r,text='Homing Missile + Shield on one LEFT ARM',style='Experiment.TButton',
                   command=self.experiment_missile_shield).pack(side='left',padx=(0,9))
        ttk.Button(r,text='All identified AUTO SKILLS on this item',style='Experiment.TButton',
                   command=self.experiment_all_auto).pack(side='left',padx=(0,9))
        ttk.Button(r,text='Export effect list CSV',command=self.export_effects).pack(side='right')
        tk.Label(experiment,text='Unverified in-game: multiple active abilities, more than 4 total effects, auto activation and cross-slot triggers. '
                 'Export a separate save copy and test one change at a time.',bg='#fff1d7',fg='#714212',
                 justify='left',anchor='w',wraplength=1100,padx=9,pady=6).pack(fill='x',pady=(6,0))
        ttk.Label(self,textvariable=self.status,style='Sub.TLabel',wraplength=1100).pack(anchor='w',pady=(7,0))
        self._refresh_gear()
        self._refresh_effect_options()

    def _cancel_gear_filter(self,event=None):
        if event is None or event.widget is self:
            if self._filter_after is not None:
                self.after_cancel(self._filter_after)
                self._filter_after=None

    def _schedule_gear_filter(self,*_):
        self._cancel_gear_filter()
        self._filter_after=self.after(150,self._run_gear_filter)

    def _run_gear_filter(self):
        self._filter_after=None
        self._refresh_gear()

    def _sort_gear(self,key):
        self._sort_reverse=(not self._sort_reverse) if self._sort_col==key else False
        self._sort_col=key;self._refresh_gear()

    def _refresh_gear(self):
        q=self.search.get().strip().casefold();slot=self.gear_slot.get();rarity=self.rarity.get()
        order=self.items[:]
        def key(g):
            vals={'index':g['index'],'slot':g['slot'],'name':g['name'],
                  'rarity':{'Common':1,'Uncommon':2,'Rare':3,'Epic':4,'Legendary':5}.get(g['rarity'],0)}
            if self._sort_col in vals:return vals[self._sort_col]
            kind={'passives':'Passive','autos':'Auto','actives':'Active'}.get(self._sort_col)
            if kind:return passive_budget(self._specs_for(g['index'])) if kind=='Passive' else count_kinds(self._specs_for(g['index']))[kind]
            return g['index']
        order.sort(key=key,reverse=self._sort_reverse)
        self.gear_tree.delete(*self.gear_tree.get_children())
        n=0
        for g in order:
            specs=self._specs_for(g['index']);count=count_kinds(specs)
            content=' '.join([g['code'],g['name'],g['tag'],g['rarity']]+[str(s.identifier)+' '+readable(s) for s in specs]).casefold()
            if q and q not in content:continue
            if slot!='Any slot' and g['slot']!=slot:continue
            if rarity!='Any rarity' and g['rarity']!=rarity:continue
            if self.equipped_only.get() and not g['equipped']:continue
            is_error=passive_budget(specs)>MAX_PASSIVE
            tags=('danger',) if is_error else ('even' if n%2==0 else 'odd',)
            name=f"{g['code']}"+('  [ON]' if g['equipped'] else '')+('  *' if g['index'] in self.editor.gear_effect_plans else '')
            self.gear_tree.insert('','end',iid=str(g['index']),values=(g['index']+1,g['slot'],name,
                g['rarity'],passive_budget(specs),count['Auto'],count['Active']),tags=tags)
            n+=1
        self.gear_count.set(f'{n} of {len(self.items)} items shown   •   orange = over four passive effects in source')
        if self.selected_gear is not None and self.gear_tree.exists(str(self.selected_gear)):
            self.gear_tree.selection_set(str(self.selected_gear))

    def _specs_for(self,ix):
        return list(self.editor.gear_effect_plans.get(ix,get_effect_specs(self.parser,ix)))
    def _specs(self):return self._specs_for(self.selected_gear) if self.selected_gear is not None else []

    def _select_index(self,ix):
        self.selected_gear=ix
        if self.gear_tree.exists(str(ix)):
            self.gear_tree.selection_set(str(ix));self.gear_tree.see(str(ix))
        self._show_item()

    def _on_gear_selected(self,event=None):
        sel=self.gear_tree.selection()
        if sel:
            ix=int(sel[0])
            if self.selected_gear != ix:
                self.selected_gear=ix;self._show_item()

    def _show_item(self):
        if self.selected_gear is None:return
        g=self.by_index[self.selected_gear];specs=self._specs()
        self.gear_title.set(f'{g["slot"]}  /  {g["code"]}  —  {g["rarity"]}')
        self.gear_subtitle.set(f"PWR {g['power']}   •   {'Equipped' if g['equipped'] else 'Not equipped'}   •   item #{g['index']+1}")
        self.summary.set(describe_plan(specs)+('    [STAGED]' if self.selected_gear in self.editor.gear_effect_plans else ''))
        self.effects_tree.delete(*self.effects_tree.get_children())
        for i,s in enumerate(specs):
            kind=skill_kind(s)
            tag='danger' if kind in ('Passive','Conditional') and passive_budget(specs)>MAX_PASSIVE else 'even' if i%2==0 else 'odd'
            self.effects_tree.insert('','end',iid=str(i),values=(i+1,kind,readable(s),s.level,
                    condition_info(s.trigger)[0]),tags=(tag,))
        self.selected_slot=None
        self.detail.set('Select an effect for its exact ID. Conditional stat buffs count toward the 4-passive limit.')
        self._refresh_effect_options()

    def _on_effect_selected(self,event=None):
        sel=self.effects_tree.selection()
        if not sel:return
        self.selected_slot=int(sel[0]);spec=self._specs()[self.selected_slot]
        ef=effect_info(spec.identifier);condition=condition_info(spec.trigger)
        self.detail.set(f'{ef[0]}  •  {skill_kind(spec)}  •  internal level {spec.level}\n'
                        f'{ef[1]}   |   {condition[0]}\nID: {spec.identifier}')
        self.effect_level.set(str(spec.level))
        for lbl,(eid,tid) in self.option_lookup.items():
            if (eid,tid)==(spec.identifier,spec.trigger):
                self.effect_kind.set(skill_kind(spec));self._refresh_effect_options();self.effect_select.set(lbl);break

    def _refresh_effect_options(self):
        selected=self.effect_select.get();kind_filter=self.effect_kind.get()
        g=self.by_index.get(self.selected_gear)
        out={}
        slot_pairs=set()
        if g:
            for other in self.items:
                if other['slot']==g['slot']:
                    for s in get_effect_specs(self.parser,other['index']):
                        slot_pairs.add((s.identifier,s.trigger))
        for kind,name,when,key,s in self.all_options:
            if kind_filter not in ('All effect types',kind):continue
            if kind=='Active':
                if not g or g['slot']!='Left arm' or ACTIVE_TO_MODEL.get(token(s.identifier))!=g['code']:continue
            if kind=='Auto' and g and key not in slot_pairs and not self.cross_slot.get():continue
            label=f'{kind:<11}  |  {name}  |  {when}  [{token(s.identifier)}]'
            out[label]=key
        self.option_lookup=out
        self.effect_box.configure(values=list(out))
        if selected in out:self.effect_select.set(selected)
        elif out:self.effect_select.set(next(iter(out)))
        else:self.effect_select.set('')

    def _on_choice(self,event=None):
        pair=self.option_lookup.get(self.effect_select.get())
        if pair:self.effect_level.set(str(self.known[pair]['spec'].level))

    def _choose(self):
        if self.selected_gear is None:raise SaveError('Choose equipment first.')
        key=self.option_lookup.get(self.effect_select.get())
        if key is None:raise SaveError('Choose an observed effect in the dropdown.')
        try:level=int(self.effect_level.get())
        except ValueError:raise SaveError('Internal level must be an integer from -1 to 100.')
        if not -1<=level<=100:raise SaveError('Internal level must be -1 to 100.')
        return EffectSpec(*key,level)

    def _permission(self):
        return dict(getattr(self.editor,'gear_plan_permissions',{}).get(self.selected_gear,{}))

    def _stage(self,specs,*,mixed_actions=False,cross_slot_auto=False):
        if self.selected_gear is None:raise SaveError('Choose equipment first.')
        opts=self._permission()
        opts['mixed_actions']=bool(mixed_actions or opts.get('mixed_actions'))
        opts['cross_slot_auto']=bool(cross_slot_auto or opts.get('cross_slot_auto'))
        # Do not retain experiment permissions after experimental effects were removed.
        if not {token(s.identifier) for s in specs}.issuperset({'0004_HomingMissile','0011_ReflectiveBeamBarrier'}):
            opts['mixed_actions']=False
        if not any(skill_kind(s)=='Auto' and
                   not self._auto_same_slot(s) for s in specs):
            opts['cross_slot_auto']=False
        validate_plan(self.parser,self.by_index[self.selected_gear],specs,inventory,get_effect_specs,
                      mixed_actions=opts['mixed_actions'],cross_slot_auto=opts['cross_slot_auto'])
        self.editor.gear_effect_plans[self.selected_gear]=list(specs)
        self.editor.gear_plan_permissions[self.selected_gear]=opts
        self.editor._update_badges()
        self.status.set('STAGED  •  '+describe_plan(specs)+'   •   use Review & Save to export a copy')
        self._show_item();self._refresh_gear()

    def _auto_same_slot(self,spec):
        if self.selected_gear is None:return False
        g=self.by_index[self.selected_gear]
        return any(it['slot']==g['slot'] and any(s.identifier==spec.identifier and s.trigger==spec.trigger
                   for s in get_effect_specs(self.parser,it['index'])) for it in self.items)

    def add_slot(self):
        try:
            spec=self._choose();now=self._specs()
            if skill_kind(spec)=='Active' and any(skill_kind(s)=='Active' for s in now):
                raise SaveError('Ordinary edits allow one model-matched active action. Use the specific Missile + Shield experiment for two.')
            now.append(spec)
            self._stage(now,cross_slot_auto=self.cross_slot.get() and skill_kind(spec)=='Auto')
        except Exception as e:self.editor.alert(e)

    def replace_slot(self):
        try:
            if self.selected_slot is None:raise SaveError('Select an existing effect row first.')
            now=self._specs();spec=self._choose()
            now[self.selected_slot]=spec
            self._stage(now,cross_slot_auto=self.cross_slot.get() and skill_kind(spec)=='Auto')
        except Exception as e:self.editor.alert(e)

    def remove_selected(self):
        try:
            if self.selected_slot is None:raise SaveError('Select an effect row to remove.')
            now=self._specs();now.pop(self.selected_slot)
            self._stage(now)
        except Exception as e:self.editor.alert(e)

    def _reorder(self,delta):
        try:
            if self.selected_slot is None:raise SaveError('Select an effect first.')
            arr=self._specs();target=self.selected_slot+delta
            if not 0<=target<len(arr):return
            arr[self.selected_slot],arr[target]=arr[target],arr[self.selected_slot]
            self._stage(arr)
            self.effects_tree.selection_set(str(target));self._on_effect_selected()
        except Exception as e:self.editor.alert(e)

    def undo_gear(self):
        if self.selected_gear is None:return
        self.editor.gear_effect_plans.pop(self.selected_gear,None)
        self.editor.gear_plan_permissions.pop(self.selected_gear,None)
        self.editor._update_badges();self.status.set('This item was reset to its original saved effects.')
        self._show_item();self._refresh_gear()

    def normalize_passives(self):
        try:
            arr=self._specs();already=[];n=0
            for s in arr:
                if skill_kind(s) in ('Passive','Conditional'):
                    if n>=MAX_PASSIVE:continue
                    n+=1
                already.append(s)
            if len(already)==len(arr):
                self.status.set('Already within the four-passive limit. No change staged.');return
            if not messagebox.askyesno('Trim passive effects',
                f'Trim {len(arr)-len(already)} excess passive records from this item?\n\n'
                'Keeps the first FOUR passive buffs (including conditional ones), plus all active and auto skills.\n'
                'The removal will be shown in Review & Save.',parent=self):return
            self._stage(already)
        except Exception as e:self.editor.alert(e)

    def _passive_bounded(self,arr):
        count=0;new=[]
        for s in arr:
            if skill_kind(s) in ('Passive','Conditional'):
                if count>=MAX_PASSIVE:continue
                count+=1
            new.append(s)
        return new

    def experiment_missile_shield(self):
        try:
            if self.selected_gear is None:raise SaveError('Select gear first.')
            g=self.by_index[self.selected_gear]
            if g['slot']!='Left arm' or g['code'] not in ('MissileLauncher','ReflectiveBeamBarrier'):
                raise SaveError('Choose a LEFT ARM MissileLauncher or ReflectiveBeamBarrier model. '
                                'These are the two verified native models in your save.')
            matches={token(s.identifier):s for data in self.known.values() for s in (data['spec'],)
                     if token(s.identifier) in ('0004_HomingMissile','0011_ReflectiveBeamBarrier')}
            if len(matches)!=2:raise SaveError('Both genuine skill templates must be present in the loaded save.')
            normal=self._passive_bounded([s for s in self._specs() if skill_kind(s)!='Active'])
            # Native action first, experimental second. Do not silently retain old wrong-model actions.
            names=['0004_HomingMissile','0011_ReflectiveBeamBarrier']
            names.sort(key=lambda x: ACTIVE_TO_MODEL[x]!=g['code'])
            specs=[matches[k] for k in names]+normal
            auto_cross=any(skill_kind(s)=='Auto' and not self._auto_same_slot(s) for s in specs)
            if not messagebox.askyesno('EXPERIMENT — two active actions',
                f'Item: {g["slot"]} / {g["code"]}\n\n'
                'Add native active and SECOND cross-model action:\n'
                '  • Homing Missile (MissileLauncher)\n  • Reflective Beam Barrier (Shield)\n\n'
                'At most 4 passive effects are retained. This exact dual-action combination is UNVERIFIED.\n'
                'The game may ignore the second action or overwrite which action is bound to a button.\n\n'
                'Stage for a separate-copy test?',parent=self):return
            self._stage(specs,mixed_actions=True,cross_slot_auto=auto_cross)
        except Exception as e:self.editor.alert(e)

    def experiment_all_auto(self):
        try:
            if self.selected_gear is None:raise SaveError('Choose gear first.')
            g=self.by_index[self.selected_gear]
            sources=enumerate_auto_templates(self.parser,g,inventory,get_effect_specs)
            if not sources:raise SaveError('No 02xx automatic skill templates observed.')
            present={token(s.identifier) for s in self._specs() if skill_kind(s)=='Auto'}
            to_add=[(s,slot) for s,slot in sources if token(s.identifier) not in present]
            if not to_add:raise SaveError('All currently identified automatic effect IDs are already present on this item.')
            cross=[(s,slot) for s,slot in to_add if slot!=g['slot']]
            arr=self._passive_bounded(self._specs())
            arr.extend(EffectSpec(s.identifier,s.trigger,s.level) for s,_ in to_add)
            names='\n'.join('  • '+readable(s)+' — '+condition_info(s.trigger)[0]
                            + (' [cross-slot template]' if src!=g['slot'] else '') for s,src in to_add)
            if not messagebox.askyesno('EXPERIMENT — add all known auto skills',
                f'Item: {g["slot"]} / {g["code"]}\n'
                f'Add {len(to_add)} distinct 02xx automatic skill types:\n{names}\n\n'
                f'Cross-slot templates: {len(cross)}. These may have the wrong activation conditions '
                'for this body slot and could be ignored by the game.\n\n'
                f'Total after staging: {len(arr)} effect records, with ≤4 passives.\n'
                'Stage for separate-copy verification?',parent=self):return
            # Explicit user confirmation above authorises cross-slot experiment for this item.
            self._stage(arr,cross_slot_auto=bool(cross))
        except Exception as e:self.editor.alert(e)

    def _copy_gear(self,event=None):
        ix=self.gear_tree.selection()
        if ix:
            data='\n'.join('\t'.join(map(str,self.gear_tree.item(k,'values'))) for k in ix)
            self.clipboard_clear();self.clipboard_append(data)
        return 'break'

    def _copy_effects(self,event=None):
        ix=self.effects_tree.selection()
        if ix:
            data='\n'.join('\t'.join(map(str,self.effects_tree.item(k,'values'))) for k in ix)
            self.clipboard_clear();self.clipboard_append(data)
        return 'break'

    def export_effects(self):
        if self.selected_gear is None:return self.editor.alert('Choose equipment first.')
        path=filedialog.asksaveasfilename(parent=self,defaultextension='.csv',
            initialfile=f'SND_gear_{self.selected_gear+1}_effects.csv',filetypes=[('CSV file','*.csv')])
        if not path:return
        try:
            with open(path,'w',encoding='utf-8-sig',newline='') as f:
                w=csv.writer(f);w.writerow(['slot','type','name','level','trigger','effect_id','trigger_id'])
                for i,s in enumerate(self._specs()):
                    w.writerow([i+1,skill_kind(s),readable(s),s.level,condition_info(s.trigger)[0],s.identifier,s.trigger])
            self.status.set('Exported effect comparison table: '+path)
        except OSError as e:self.editor.alert(e)
