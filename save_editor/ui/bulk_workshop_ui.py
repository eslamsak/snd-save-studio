"""v2.4 bulk workshop: all changes are staged, never written from this page."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from ..core.snd_core import SaveError
from ..core.bulk_workshop_core import (catalog, inventory_counts, planned_inventory_changes,
                                build_gear_plans, export_all_skill_records, all_skill_records)
from ..core.gear_effects_lab import inventory
from ..core.snd_descriptions import equipment_info

def short(tag):
    if tag.startswith('Inventory.Money.Organs.'):
        bits=tag.removeprefix('Inventory.Money.Organs.').split('.')
        rank,beast=bits[:2]
        names={'Gaikotsu':'Skeleton (Gaikotsu)','Willowisp':'Will-o\'-the-Wisp','Lizardman':'Lizardman',
               'Bigfoot':'Bigfoot','Balrog':'Balrog','Wyvern':'Wyvern'}
        suffix=f' / variant {bits[2]}' if len(bits)>2 else ''
        return f'{names.get(beast,beast)} / {rank.lower()}{suffix} organ'
    return tag.removeprefix('Inventory.').replace('Money.','').replace('EquipmentModel.','OT part / ')

class BulkWorkshop(ttk.Frame):
    def __init__(self,editor,parent):
        super().__init__(parent)
        self.editor=editor;self.p=editor.parser
        ttk.Label(self,text='Bulk Workshop | inventory, gear and skill database',style='Section.TLabel').pack(anchor='w',pady=(0,4))
        ttk.Label(self,text='All actions STAGE changes. Nothing is written until Review & Save. Export a separate copy first.',style='Sub.TLabel').pack(anchor='w',pady=(0,8))
        book=ttk.Notebook(self);book.pack(fill='both',expand=True)
        for title,fn in [('Organs + items',self._inventory),('Equipment mass edit',self._gear),('Skill database',self._skills),('More modifications',self._ideas)]:
            page=ttk.Frame(book,padding=10);book.add(page,text=title);fn(page)
        bar=ttk.Frame(self);bar.pack(fill='x',pady=8)
        self.status=tk.StringVar(value='Source: current loaded SlotData save. Native maximum number of effect slots remains unverified.')
        ttk.Label(bar,textvariable=self.status).pack(side='left',fill='x',expand=True)
        ttk.Button(bar,text='Review all staged changes  →',style='Accent.TButton',command=lambda:editor.switch_tab(editor.tab_review)).pack(side='right')

    def _table(self,parent,cols,widths,height=12):
        """Sortable, horizontal+vertical scrollable, keyboard-accessible table."""
        wrap=ttk.Frame(parent);wrap.pack(fill='both',expand=True,pady=(6,8))
        tree=ttk.Treeview(wrap,columns=cols,show='headings',height=height,selectmode='extended')
        original_order=list(cols)
        sort_state={}
        def sorter(col):
            reverse=not sort_state.get(col,True)
            sort_state.clear();sort_state[col]=reverse
            def key(iid):
                v=tree.set(iid,col)
                try:return (0,float(v.replace(',','')))
                except ValueError:return (1,v.casefold())
            for ix,iid in enumerate(sorted(tree.get_children(''),key=key,reverse=reverse)):
                tree.move(iid,'',ix)
        for c,w in zip(cols,widths):
            tree.heading(c,text=c,command=lambda col=c:sorter(col))
            tree.column(c,width=w,minwidth=50,anchor='w',stretch=c==cols[-1])
        scroll_y=ttk.Scrollbar(wrap,orient='vertical',command=tree.yview)
        scroll_x=ttk.Scrollbar(wrap,orient='horizontal',command=tree.xview)
        tree.configure(yscrollcommand=scroll_y.set,xscrollcommand=scroll_x.set)
        scroll_y.pack(side='right',fill='y')
        scroll_x.pack(side='bottom',fill='x')
        tree.pack(side='left',fill='both',expand=True)
        def copy_rows(event=None):
            ids=tree.selection()
            if ids:
                text='\n'.join('\t'.join(str(v) for v in tree.item(i,'values')) for i in ids)
                tree.clipboard_clear();tree.clipboard_append(text)
            return 'break'
        tree.bind('<Control-c>',copy_rows)
        tree.bind('<Control-a>',lambda e:(tree.selection_set(tree.get_children()),'break')[1])
        return tree

    def _inventory(self,page):
        entries=inventory_counts(self.p)
        organs=[x for x in entries if x['category']=='Organs']
        tk.Label(page,text=f'Located {len(organs)} organ stacks, {len(entries)} total inventory counts. Quantities are owned stock, NOT drop probabilities.',
                 bg='#e8f0fe',fg='#15345d',justify='left',anchor='w',padx=12,pady=9).pack(fill='x')
        bar=ttk.Frame(page);bar.pack(fill='x',pady=6)
        ttk.Label(bar,text='Edit category:').pack(side='left')
        self.inv_scope=tk.StringVar(value='Organs')
        box=ttk.Combobox(bar,textvariable=self.inv_scope,values=['Organs','Materials / currency','All stackable items'],width=23,state='readonly')
        box.pack(side='left',padx=6)
        ttk.Label(bar,text='Set every matching stack to:').pack(side='left',padx=(12,3))
        self.inv_amount=tk.StringVar(value='100')
        ttk.Entry(bar,textvariable=self.inv_amount,width=9).pack(side='left')
        for val in (10,100,1000):
            ttk.Button(bar,text=str(val),command=lambda n=val:self.inv_amount.set(str(n))).pack(side='left',padx=3)
        ttk.Button(bar,text='STAGE BULK COUNTS',style='Accent.TButton',command=self._stage_inventory).pack(side='right')
        sr=ttk.Frame(page);sr.pack(fill='x',pady=(2,0))
        ttk.Label(sr,text='10 / 100 / 1000 are shortcuts; custom values allowed.',style='Sub.TLabel').pack(side='left')
        ttk.Label(sr,text='Find item or ID:').pack(side='left',padx=(28,5))
        self.inventory_search=tk.StringVar()
        ttk.Entry(sr,textvariable=self.inventory_search,width=28).pack(side='left')
        tree=self._table(page,('Category','Item (best-known name)','Saved count','Internal identifier'),[170,260,85,430])
        def filter_list(*_):
            q=self.inventory_search.get().strip().lower()
            scope=self.inv_scope.get()
            for child in tree.get_children():tree.delete(child)
            for idx,x in enumerate(entries):
                if scope!='All stackable items' and x['category']!=scope:continue
                if scope=='All stackable items' and x['category']=='Collectibles / unlock items':continue
                if q and q not in (x['tag']+' '+short(x['tag'])+' '+x['category']).lower():continue
                tree.insert('','end',iid=str(idx),values=(x['category'],short(x['tag']),x['value'],x['tag']))
        debounce=[None]
        def schedule_filter(*_):
            if debounce[0] is not None:page.after_cancel(debounce[0])
            debounce[0]=page.after(150,lambda:(debounce.__setitem__(0,None),filter_list()))
        self.inventory_search.trace_add('write',schedule_filter)
        self.inv_scope.trace_add('write',filter_list)
        filter_list()
        self.inv_tree=tree
        foot=ttk.Frame(page);foot.pack(fill='x',pady=4)
        ttk.Button(foot,text='Select all organs',command=lambda:self._select_category('Organs')).pack(side='left')
        ttk.Button(foot,text='Stage quantity for SELECTED inventory rows only',command=self._stage_inventory_selected).pack(side='left',padx=8)
        ttk.Label(foot,text='Event collectibles are excluded from mass edits; gifts are excluded.',style='Sub.TLabel').pack(side='right')
        self.inv_entries=entries

    def _select_category(self,cat):
        chosen=[str(ix) for ix,x in enumerate(self.inv_entries) if x['category']==cat and self.inv_tree.exists(str(ix))]
        self.inv_tree.selection_set(chosen)
        if chosen:self.inv_tree.see(chosen[0])

    def _amount(self):
        try: n=int(self.inv_amount.get())
        except (TypeError,ValueError):raise SaveError('Enter a whole-number inventory quantity')
        if not 0<=n<=999999:raise SaveError('Quantity must be between 0 and 999,999')
        return n

    def _stage_inventory(self):
        try:
            n=self._amount();scope=self.inv_scope.get()
            changes=planned_inventory_changes(self.p,self.editor.changes,n,scope)
            self._confirm_stock(changes,n,scope)
        except Exception as e:self.editor.alert(e)

    def _stage_inventory_selected(self):
        try:
            n=self._amount();selected=[self.inv_entries[int(idx)] for idx in self.inv_tree.selection()]
            changes={x['path']:n for x in selected if x['value']!=n and x['category']!='Collectibles / unlock items'}
            self._confirm_stock(changes,n,'selected rows')
        except Exception as e:self.editor.alert(e)

    def _confirm_stock(self,changes,n,scope):
        if not changes:raise SaveError('No eligible stacks need changing.')
        if not messagebox.askyesno('Stage inventory bulk edit',f'Set {len(changes)} existing {scope} counts to {n}?\n\n'
               'This changes quantities only; it does not create missing items or improve drop chances.',parent=self):return
        self.editor.changes.update(changes);self.editor._update_badges()
        self.status.set(f'Staged {len(changes)} stock counts at {n}. Review & Save to export/install.')

    def _gear(self,page):
        gear=inventory(self.p); self.gear_items=gear
        equipped=sum(1 for g in gear if g['equipped'])
        tk.Label(page,text=(f'Found {len(gear)} owned OT pieces; {equipped} equipped. '
                              'At most FOUR passive effect records per item (drop-rate copies + other passives). '
                              'Auto skills and native model-specific left-arm active skills are separate from this limit.'),
                 bg='#fff3d6',fg='#713f12',justify='left',anchor='w',wraplength=1050,padx=12,pady=10).pack(fill='x')
        opt=ttk.Frame(page);opt.pack(fill='x',pady=7)
        ttk.Label(opt,text='Apply to:').pack(side='left')
        self.gear_scope=tk.StringVar(value='Equipped only')
        ttk.Combobox(opt,textvariable=self.gear_scope,values=['Equipped only','Selected rows','All owned gear'],state='readonly',width=20).pack(side='left',padx=5)
        ttk.Label(opt,text='Drop copies:').pack(side='left',padx=(14,2))
        self.dropcopies=tk.StringVar(value='3');ttk.Entry(opt,textvariable=self.dropcopies,width=4).pack(side='left')
        ttk.Label(opt,text='Level:').pack(side='left',padx=(14,2))
        self.level=tk.StringVar(value='100');ttk.Entry(opt,textvariable=self.level,width=5).pack(side='left')
        self.passives=tk.BooleanVar(value=False);self.autos=tk.BooleanVar(value=False)
        ttk.Checkbutton(opt,text='Fill spare passive slots (up to 4)' ,variable=self.passives).pack(side='left',padx=(12,5))
        ttk.Checkbutton(opt,text='Also same-slot auto skills',variable=self.autos).pack(side='left',padx=5)
        tree=self._table(page,('Index','Slot','Gear identifier','Rarity','Equipped','Effects','Native active'),[50,95,260,85,78,65,130],height=10)
        from ..core.bulk_workshop_core import _native_active
        for g in gear:
            try: acts=', '.join(s.identifier.rsplit('.',1)[-1] for s in _native_active(self.p,g)) or '—'
            except SaveError:acts='UNVERIFIED'
            tree.insert('','end',iid=str(g['index']),values=(g['index']+1,g['slot'],g['tag'].split('.')[-1],g['rarity'],
                                                              'Yes' if g['equipped'] else 'No',len(g['effects']),acts))
        self.gear_tree=tree
        filters=ttk.Frame(page);filters.pack(fill='x',pady=(0,5))
        ttk.Label(filters,text='Find gear / effect / ID:').pack(side='left',padx=(0,4))
        self.gear_query=tk.StringVar()
        ttk.Entry(filters,textvariable=self.gear_query,width=26).pack(side='left',padx=(0,8))
        ttk.Label(filters,text='Rarity:').pack(side='left')
        self.gear_rarity=tk.StringVar(value='All')
        ttk.Combobox(filters,textvariable=self.gear_rarity,state='readonly',width=16,
            values=['All','Legendary','Epic','Rare','Uncommon','Common']).pack(side='left',padx=(5,8))
        self.gear_equipped_only=tk.BooleanVar(value=False)
        ttk.Checkbutton(filters,text='Equipped only',variable=self.gear_equipped_only).pack(side='left')
        self.gear_shown=tk.StringVar()
        ttk.Label(filters,textvariable=self.gear_shown).pack(side='right',padx=8)
        def update_gear_filter(*_):
            q=self.gear_query.get().strip().casefold()
            tier=self.gear_rarity.get()
            allowed=[]
            for g in gear:
                raw=(g['name']+' '+g['tag']+' '+' '.join(e['name'] for e in g['effects'])).casefold()
                show=(not q or q in raw) and (tier=='All' or g['rarity']==tier) and \
                     (not self.gear_equipped_only.get() or g['equipped'])
                iid=str(g['index'])
                if show:
                    # Detach preserves each row without losing its original ID.
                    tree.reattach(iid,'','end')
                    allowed.append(iid)
                else:tree.detach(iid)
            self.gear_shown.set(f'{len(allowed)} / {len(gear)} shown')
        gear_debounce=[None]
        def schedule_gear_filter(*_):
            if gear_debounce[0] is not None:page.after_cancel(gear_debounce[0])
            gear_debounce[0]=page.after(150,lambda:(gear_debounce.__setitem__(0,None),update_gear_filter()))
        self.gear_query.trace_add('write',schedule_gear_filter)
        self.gear_rarity.trace_add('write',update_gear_filter)
        self.gear_equipped_only.trace_add('write',update_gear_filter)
        update_gear_filter()
        bar=ttk.Frame(page);bar.pack(fill='x',pady=8)
        ttk.Button(bar,text='Select equipped',command=lambda:self.gear_tree.selection_set([str(g['index']) for g in gear if g['equipped']])).pack(side='left')
        ttk.Button(bar,text='STAGE GEAR MASS EDIT',style='Accent.TButton',command=self._stage_gear).pack(side='right')
        ttk.Label(page,text=('POLICY: no more than 4 passives per item. Auto skills do not consume the passive budget. Previously edited gear can contain over 4 total effects. '
                             'Preview and export a COPY first. No actual 5× drop-rate stacking is established.'),
                 style='Sub.TLabel',wraplength=950).pack(anchor='w')

    def _stage_gear(self):
        try:
            scope=self.gear_scope.get()
            indices=([g['index'] for g in self.gear_items if g['equipped']] if scope.startswith('Equipped') else
                      [g['index'] for g in self.gear_items] if scope=='All owned gear' else
                      [int(x) for x in self.gear_tree.selection()])
            try: copies=int(self.dropcopies.get());level=int(self.level.get())
            except ValueError:raise SaveError('Drop copies and skill level must be integers.')
            plans=build_gear_plans(self.p,indices,copies,level,self.passives.get(),self.autos.get())
            nrec=sum(len(x) for x in plans.values());nactive=sum(sum(s.identifier.rsplit('.',1)[-1].startswith(('0001_','0002_','0004_','0009_','0011_')) for s in v) for v in plans.values())
            if not messagebox.askyesno('Confirm experimental equipment rebuild',
                f'Stage {nrec} effect records on {len(plans)} pieces, preserving/recovering {nactive} verified action entries?\n\n'
                'This replaces existing effect arrays; beyond four TOTAL is still an experimental configuration.\n'
                'Save structure can be validated offline; actual in-game effects / stacking are NOT proven.\n'
                'Please export a separate save copy before installing.',parent=self):return
            self.editor.gear_effect_plans.update(plans);self.editor._update_badges()
            self.status.set(f'Staged {len(plans)} gear pieces / {nrec} effects, ≤4 passives per item. Native active skills matched by equipment model.')
        except Exception as e:self.editor.alert(e)

    def _skills(self,page):
        data=all_skill_records(self.p)
        from collections import Counter
        counts=Counter(x['system'] for x in data)
        tk.Label(page,text=(f'{len(data)} observed records: {counts["OT Body Hack"]} gear effect/trigger entries, '
                 f'{counts["Bessie Burger"]} zombie receipt tags, {counts["Style / core progression"]} Style progress entries. '
                 'Names inferred from internal IDs are NOT officially translated or verified for gameplay.'),
                 bg='#e8f0fe',fg='#15345d',justify='left',anchor='w',wraplength=1000,padx=10,pady=9).pack(fill='x')
        bar=ttk.Frame(page);bar.pack(fill='x',pady=6)
        ttk.Button(bar,text='Export ALL skills CSV',command=lambda:self._export('.csv')).pack(side='left',padx=4)
        ttk.Button(bar,text='Export ALL skills JSON',command=lambda:self._export('.json')).pack(side='left',padx=4)
        ttk.Label(bar,text='Search:').pack(side='left',padx=(12,2))
        self.skill_query=tk.StringVar()
        ttk.Entry(bar,textvariable=self.skill_query,width=20).pack(side='left')
        self.skill_filter=tk.StringVar(value='All systems')
        ttk.Combobox(bar,textvariable=self.skill_filter,values=['All systems','OT Body Hack','Bessie Burger','Style / core progression'],state='readonly',width=23).pack(side='right')
        tree=self._table(page,('System','Type','Skill / record name','When it works','Internal tag'),[155,160,210,190,310])
        self.skill_tree=tree
        def reload(*_):
            for x in tree.get_children():tree.delete(x)
            query=self.skill_query.get().lower().strip()
            for i,row in enumerate(data):
                if self.skill_filter.get() not in ('All systems',row['system']):continue
                if query and not any(query in str(v).lower() for v in row.values()):continue
                tree.insert('','end',iid=str(i),values=(row['system'],row['kind'],row['name'],row['trigger'],row['tag'].split('.')[-1]))
        skill_debounce=[None]
        def schedule_skills(*_):
            if skill_debounce[0] is not None:page.after_cancel(skill_debounce[0])
            skill_debounce[0]=page.after(150,lambda:(skill_debounce.__setitem__(0,None),reload()))
        self.skill_filter.trace_add('write',reload);self.skill_query.trace_add('write',schedule_skills);reload()
        detail=tk.StringVar(value='Select a record to see its source and limitations.')
        ttk.Label(page,textvariable=detail,wraplength=1000,justify='left').pack(anchor='w',pady=5)
        def selected(_):
            sel=tree.selection()
            if sel:
                r=data[int(sel[0])];detail.set(f'{r["name"]} | {r["certainty"]} | Internal tag: {r["tag"]}')
        tree.bind('<<TreeviewSelect>>',selected)

    def _export(self,ext):
        dest=filedialog.asksaveasfilename(defaultextension=ext,initialfile='SND_skills_observed_v2.4'+ext,
                 filetypes=[('CSV file','*.csv')] if ext=='.csv' else [('JSON file','*.json')],parent=self)
        if dest:
            try:
                count=export_all_skill_records(self.p,Path(dest));self.status.set(f'Exported {count} skill / progress records to {dest}')
            except Exception as e:self.editor.alert(e)

    def _ideas(self,page):
        text=(
            'OTHER USEFUL SAVE MODIFICATIONS — Evidence and risks\n\n'
            '1. OT Energy and Scrap: editable owned currency counts; safe to stage through Organs + Items (within numeric range).\n\n'
            '2. Existing organ stacks: quantities editable individually or en masse; missing organ species cannot be safely invented from this save alone.\n\n'
            '3. Equipment rarity and PWR: fields exist on owned pieces. Rarity label is separate from effect power; inspect saved effect arrays.\n\n'
            '4. Core/Style experience: 12 recorded enemy types have editable TotalExp and BiteCounter fields. Actual next-run unlock threshold needs testing.\n\n'
            '5. Persistent Growth: three saved ranks (Duration, AttackUp, Accumulation) can be inspected via Advanced / Compare. Their caps and exact effects are NOT verified.\n\n'
            '6. Zombie receipt unlock records: existing set stores 52 receipt IDs. Do not confuse unlocked shop receipts with an active in-dungeon buff.\n\n'
            '7. Monster rarity / elite spawn rates / exposed cores on every parry: no verified save values control these mechanics. Likely runtime gameplay logic; do not patch unrelated counters.\n\n'
            '8. Game timer: prior-run timer fields are historical, not a verified 30-minute dungeon timer override. Use a before/after upgrade diff.\n\n'
            'IMPORTANT: Tools only change actual fields observed in this save. Nothing on this page adds unverifiable items or alters game code.'
        )
        container=ttk.Frame(page);container.pack(fill='both',expand=True)
        box=tk.Text(container,wrap='word',font=('Segoe UI',11),background='#ffffff',foreground='#1e293b',padx=15,pady=15)
        box.insert('1.0',text);box.configure(state='disabled');box.pack(fill='both',expand=True)
