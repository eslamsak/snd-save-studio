"""v2.7: searchable, sortable, keyboard-first, read-only reference explorer.

Data comes from the currently loaded, integrity-checked save. This view never
writes save bytes; edits route to existing, reviewed editors. No invented IDs.
"""
from __future__ import annotations
import csv
from collections import Counter
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from ..core.gear_effects_lab import inventory, get_effect_specs
from ..core.gear_rules_v27 import count_kinds, passive_budget, MAX_PASSIVE
from ..core.bulk_workshop_core import inventory_counts, catalog, all_skill_records
from ..core.zombie_receipts_core import purchased_receipts, seen_receipts, split_tier, RANKS
from ..core.snd_descriptions import effect_info

RARITY_ORDER = {v: i for i, v in enumerate(RANKS)}


def label_item(tag):
    # Labels derived from saved IDs, not unverified official translations.
    bits = str(tag).split('.')
    if tag.startswith('Inventory.Money.Organs.') and len(bits) >= 5:
        creature = bits[4].replace('Willowisp', "Will-o'-the-Wisp").replace('Gaikotsu', 'Skeleton')
        return f'{creature} organ ({bits[3]})' + (f' / variant {bits[5]}' if len(bits) > 5 else '')
    if tag.startswith('Inventory.'):
        return ' / '.join(bits[1:])
    return tag.rsplit('.', 1)[-1]


def label_receipt(skill):
    import re
    value = skill.removeprefix('LevelUpReceipt.Receipt.')
    return re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', value).replace('_', ' ')


def build_reference_data(parser):
    """Serializable / testable datasource, with no UI or filesystem dependency."""
    gear = inventory(parser)
    gear_rows = []
    for g in gear:
        effects = g['effects']
        effect_names = [e['name'] for e in effects]
        counts = count_kinds(get_effect_specs(parser,g['index']))
        warnings = []
        if passive_budget(get_effect_specs(parser,g['index'])) > MAX_PASSIVE: warnings.append('OVER passive budget')
        if counts['Active'] > 1: warnings.append('Multi-active test')
        if len(effects) > 4: warnings.append('Extra total effects')
        gear_rows.append({
            'index': g['index'] + 1,
            'name': g['name'],
            'slot': g['slot'],
            'rarity': g['rarity'],
            'power': g['power'],
            'equipped': 'Yes' if g['equipped'] else 'No',
            'effects_count': len(effects),
            'passives': passive_budget(get_effect_specs(parser,g['index'])),
            'constant_passives': counts['Passive'],
            'autos': counts['Auto'],
            'conditional': counts['Conditional'],
            'actives': counts['Active'],
            'review': '; '.join(warnings),
            'effects': ', '.join(effect_names),
            'identifier': g['tag'],
            'details': ('Equipment ID: ' + g['tag'] + '\n'
                        + 'Internal rarity: ' + str(g['rarity_label']) + '\n'
                        + 'Power: ' + str(g['power']) + '\n'
                        + 'Slot: ' + str(g['slot']) + '\n'
                        + 'Equipped: ' + str(bool(g['equipped'])) + '\n\n'
                        + f'Effect classification: {passive_budget(get_effect_specs(parser,g["index"]))}/4 passive (including {counts["Conditional"]} conditional buffs) • {counts["Auto"]} auto • {counts["Active"]} active.\n'
                        + ('NOTE: '+', '.join(warnings)+'; investigate in-game acceptance and stacking.\n\n' if warnings else '')
                        + 'Effects:\n' + ('\n'.join(
                            f"  {i+1}. {e['name']}  [level {e['level']}] — {e['trigger']}\n"
                            f"      {e['identifier']}" for i, e in enumerate(effects)) or '  None saved')
                        + '\n\nNames are from a save-ID translation dictionary; verify unfamiliar names in game.'),
        })
    inv_rows = []
    for x in inventory_counts(parser):
        inv_rows.append({
            'category': x['category'], 'name': label_item(x['tag']),
            'quantity': x['value'], 'group': x['group'],
            'identifier': x['tag'], 'path': x['path'],
            'details': f"Saved quantity: {x['value']}\nGroup: {x['group']}\nCategory: {x['category']}\n\nIdentifier:\n{x['tag']}\n\nThis is owned stock, not drop chance."
        })
    effect_rows = []
    for e in catalog(parser):
        effect_rows.append({
            'name': e['name'], 'category': e['category'],
            'trigger': e['trigger'], 'count': e['occurrences'],
            'example_level': e['example_level'],
            'identifier': e['effect_id'],
            'details': (e['name'] + '\n\n' + e['meaning'] + '\n\n'
                        + 'Condition: ' + e['trigger_description'] + '\n\n'
                        + 'Caution: ' + e['caveat'] + '\n\nEffect ID: ' + e['effect_id']
                        + '\nTrigger ID: ' + e['trigger_id']
                        + '\nName confidence: inferred from verified save ID, not a verified localized game string.'),
        })
    purchased = purchased_receipts(parser)
    shop = seen_receipts(parser)
    bought = {r['tag'] for r in purchased}
    # The shop list is 'seen/looked at', not a complete official catalogue.
    tags = sorted(set(shop) | bought)
    receipt_rows = []
    for tag in tags:
        tierinfo = split_tier(tag)
        if not tierinfo:
            # Unknown entries remain visible and searchable, never silently discarded.
            base, tier = tag.removeprefix('LevelUpReceipt.Receipt.'), 'Base receipt (no tier)'
        else:
            base, tier = tierinfo
        purchased_label = 'Yes' if tag in bought else 'N/A — base reference'
        seen_label = 'Yes' if tag in shop else 'No'
        record_type = 'Purchased tier' if tag in bought else 'Shop reference'
        receipt_rows.append({
            'name': label_receipt(base), 'tier': tier, 'purchased': purchased_label,
            'record_type': record_type, 'shop_seen': seen_label, 'identifier': tag,
            'details': (f'Zombie receipt: {label_receipt(base)}\nRecord type: {record_type}\nTier: {tier}\n'
                        f'Purchased record: {purchased_label}\nShop looked-at record: {seen_label}\n'
                        f'\n{tag}\n\n'
                        'A purchased receipt is NOT a confirmed runtime level-up selection. '
                        'Filtering purchased records does not prove Legendary-only choices.'),
        })
    skill_rows = []
    for x in all_skill_records(parser):
        skill_rows.append({
            'name': x['name'], 'system': x['system'], 'kind': x['kind'],
            'trigger': x['trigger'], 'identifier': x['tag'],
            'details': (f"{x['name']}\n\nSystem: {x['system']}\nType: {x['kind']}\n"
                        f"Condition: {x['trigger']}\n\n{x['tag']}\n\nEvidence: {x['certainty']}"),
        })
    return {
        'Equipment': gear_rows,
        'Items & organs': inv_rows,
        'Gear effects': effect_rows,
        'Zombie receipts': receipt_rows,
        'All skill records': skill_rows,
    }


PAGE_COLUMNS = {
    'Equipment': [('index', '#', 52), ('name', 'Name / save label', 210),
                  ('slot', 'Slot', 104), ('rarity', 'Rarity', 110),
                  ('power', 'Power', 75), ('equipped', 'Equipped', 85),
                  ('effects_count', 'Total', 67), ('passives', 'Passives', 70),
                  ('autos', 'Auto', 53), ('conditional', 'Conditional', 92),
                  ('actives', 'Active', 56), ('review', 'Review', 150), ('effects', 'Effect names', 300),
                  ('identifier', 'Exact ID', 245)],
    'Items & organs': [('name', 'Item / material', 260), ('category', 'Category', 200),
                       ('quantity', 'Owned', 90), ('group', 'Group', 95),
                       ('identifier', 'Exact ID', 390)],
    'Gear effects': [('name', 'Effect', 230), ('category', 'Effect type', 190),
                     ('trigger', 'Activation', 250), ('count', 'Occurrences', 100),
                     ('example_level', 'Example level', 105), ('identifier', 'Exact ID', 350)],
    'Zombie receipts': [('name', 'Zombie Skill / receipt', 270), ('tier', 'Tier', 175),
                        ('record_type', 'Record type', 135), ('shop_seen', 'Shop observed', 125),
                        ('identifier', 'Exact ID', 400)],
    'All skill records': [('name', 'Recorded name', 260), ('system', 'System', 190),
                          ('kind', 'Record type', 200), ('trigger', 'Condition', 210),
                          ('identifier', 'Exact ID', 400)],
}


class ReferenceGrid(ttk.Frame):
    def __init__(self, master, title, rows, on_edit=None):
        super().__init__(master, padding=(8, 8))
        self.title = title
        self.rows = rows
        self.columns = PAGE_COLUMNS[title]
        self.on_edit = on_edit
        self.visible = []
        self.sort_key = 'index' if title == 'Equipment' else 'name'
        self.reverse = False
        self.search = tk.StringVar()
        self.filter_a = tk.StringVar(value='All')
        self.filter_b = tk.StringVar(value='All')
        self.rows_label = tk.StringVar()
        self._debounce = None
        self._create()
        self.refresh()

    def _create(self):
        top = ttk.Frame(self)
        top.pack(fill='x', pady=(0, 6))
        ttk.Label(top, text='Search names, effects, or exact IDs:', style='Sub.TLabel').pack(side='left', padx=(0, 6))
        self.entry = ttk.Entry(top, textvariable=self.search, width=34)
        self.entry.pack(side='left', fill='x', expand=True)
        ttk.Button(top, text='Clear', command=lambda: self.search.set('')).pack(side='left', padx=(5, 12))
        ttk.Button(top, text='Copy row(s)', command=self.copy_selected).pack(side='left', padx=3)
        ttk.Button(top, text='Export filtered CSV', command=self.export_csv).pack(side='left', padx=3)
        filter_line = ttk.Frame(self)
        filter_line.pack(fill='x', pady=(0, 6))
        self.a_key, self.b_key = {
            'Equipment': ('rarity', 'slot'),
            'Items & organs': ('category', 'group'),
            'Gear effects': ('category', 'trigger'),
            'Zombie receipts': ('record_type', 'tier'),
            'All skill records': ('system', 'kind'),
        }[self.title]
        for key, state in ((self.a_key, self.filter_a), (self.b_key, self.filter_b)):
            ttk.Label(filter_line, text=key.replace('_', ' ').title() + ':').pack(side='left', padx=(5, 4))
            options = ['All'] + sorted({str(r[key]) for r in self.rows},
                                       key=lambda val: (RARITY_ORDER.get(val, 99), val))
            c = ttk.Combobox(filter_line, textvariable=state, values=options, state='readonly', width=21)
            c.pack(side='left', padx=(0, 10))
        if self.title == 'Equipment':
            self.equipped = tk.BooleanVar(value=False)
            self.legendary = tk.BooleanVar(value=False)
            self.extra_slots = tk.BooleanVar(value=False)
            self.passive_excess = tk.BooleanVar(value=False)
            ttk.Checkbutton(filter_line, text='Equipped only', variable=self.equipped,
                            command=self.refresh).pack(side='left', padx=6)
            ttk.Checkbutton(filter_line, text='Legendary only', variable=self.legendary,
                            command=self.refresh).pack(side='left', padx=6)
            ttk.Checkbutton(filter_line, text='Total effects >4', variable=self.extra_slots,
                            command=self.refresh).pack(side='left', padx=6)
            ttk.Checkbutton(filter_line, text='Passives >4', variable=self.passive_excess,
                            command=self.refresh).pack(side='left', padx=6)
        ttk.Label(filter_line, textvariable=self.rows_label).pack(side='right', padx=8)

        table_wrapper = ttk.Frame(self)
        table_wrapper.pack(fill='both', expand=True)
        cols = [c[0] for c in self.columns]
        self.tree = ttk.Treeview(table_wrapper, columns=cols, show='headings',
                                 selectmode='extended', height=10, style='Reference.Treeview')
        for key, title, width in self.columns:
            self.tree.heading(key, text=title, command=lambda x=key: self.set_sort(x))
            self.tree.column(key, width=width, minwidth=55, stretch=(key in ('name', 'identifier', 'effects')),
                             anchor='e' if key in ('index', 'power', 'quantity', 'count', 'effects_count', 'example_level') else 'w')
        self.tree.tag_configure('alternate', background='#f1f5f9')
        self.tree.tag_configure('needs_review', background='#fff2cf', foreground='#7a3800')
        y = ttk.Scrollbar(table_wrapper, orient='vertical', command=self.tree.yview)
        x = ttk.Scrollbar(table_wrapper, orient='horizontal', command=self.tree.xview)
        self.tree.configure(yscrollcommand=y.set, xscrollcommand=x.set)
        y.pack(side='right', fill='y')
        x.pack(side='bottom', fill='x')
        self.tree.pack(side='left', fill='both', expand=True)

        detailsbar = ttk.Frame(self)
        detailsbar.pack(fill='x', pady=(9, 3))
        ttk.Label(detailsbar, text='Selected record — details and exact identifiers', style='Section.TLabel').pack(side='left')
        if self.on_edit is not None:
            ttk.Button(detailsbar, text='Open editing tools', style='Accent.TButton',
                       command=self.on_edit).pack(side='right')
        self.detail = tk.Text(self, height=5, wrap='word', font=('Segoe UI', 10),
                              bg='#ffffff', fg='#172033', selectbackground='#155eef',
                              selectforeground='#ffffff', padx=10, pady=8)
        self.detail.pack(fill='x')
        self.detail.insert('1.0', 'Select a row to inspect its source identifiers and effects.')
        self.detail.configure(state='disabled')

        self.search.trace_add('write', self._schedule_refresh)
        self.filter_a.trace_add('write', lambda *_: self.refresh())
        self.filter_b.trace_add('write', lambda *_: self.refresh())
        self.tree.bind('<<TreeviewSelect>>', self._detail_selected)
        self.tree.bind('<Return>', self._detail_selected)
        self.tree.bind('<Control-c>', self.copy_selected)
        self.tree.bind('<Control-a>', self.select_all)
        self.tree.bind('<Control-f>', self.focus_search)
        self.entry.bind('<Escape>', self.clear_search)
        self.tree.bind('<Escape>', self.clear_search)
        self.tree.bind('<Double-1>', self._detail_selected)

    def _schedule_refresh(self, *_):
        if self._debounce is not None:
            self.after_cancel(self._debounce)
        self._debounce = self.after(120, self.refresh)

    def set_sort(self, key):
        if self.sort_key == key:
            self.reverse = not self.reverse
        else:
            self.sort_key = key
            self.reverse = False
        self.refresh()

    def refresh(self):
        self._debounce = None
        needle = self.search.get().casefold().strip()
        a = self.filter_a.get()
        b = self.filter_b.get()
        data = [r for r in self.rows
                if (a == 'All' or str(r[self.a_key]) == a)
                and (b == 'All' or str(r[self.b_key]) == b)
                and (not needle or needle in ' '.join(str(v) for k, v in r.items() if k != 'details').casefold())]
        if self.title == 'Equipment':
            if self.equipped.get(): data = [r for r in data if r['equipped'] == 'Yes']
            if self.legendary.get(): data = [r for r in data if r['rarity'] == 'Legendary']
            if self.extra_slots.get(): data = [r for r in data if r['effects_count'] > 4]
            if self.passive_excess.get(): data = [r for r in data if r['passives'] > MAX_PASSIVE]
        def sortval(r):
            v = r.get(self.sort_key)
            if self.sort_key in ('rarity', 'tier'): return (RARITY_ORDER.get(str(v), 99), str(v))
            if isinstance(v, (int, float)): return (0, v)
            return (1, str(v).casefold())
        data.sort(key=sortval, reverse=self.reverse)
        self.visible = data
        prior = {self.tree.item(i, 'values')[-1] for i in self.tree.selection() if self.tree.exists(i)}
        self.tree.delete(*self.tree.get_children())
        for ix, row in enumerate(data):
            vals = [row.get(key, '') for key, _, _ in self.columns]
            iid = str(ix)
            self.tree.insert('', 'end', iid=iid, values=vals,
                             tags=('needs_review',) if (self.title == 'Equipment' and row['review'])
                                  else (('alternate',) if ix % 2 else ()))
            if str(vals[-1]) in prior: self.tree.selection_add(iid)
        self.rows_label.set(f'{len(data):,} shown / {len(self.rows):,} total')
        if not data:
            self._set_details('No records match these filters. Clear search or select All.')

    def _set_details(self, text):
        self.detail.configure(state='normal')
        self.detail.delete('1.0', 'end')
        self.detail.insert('1.0', text)
        self.detail.configure(state='disabled')

    def _detail_selected(self, *_):
        sel = self.tree.selection()
        if sel:
            row = self.visible[int(sel[0])]
            self._set_details(row['details'])

    def focus_search(self, event=None):
        self.entry.focus_set()
        self.entry.selection_range(0, 'end')
        return 'break'

    def clear_search(self, event=None):
        self.search.set('')
        self.filter_a.set('All')
        self.filter_b.set('All')
        if self.title == 'Equipment':
            self.equipped.set(False)
            self.legendary.set(False)
            self.extra_slots.set(False)
            self.passive_excess.set(False)
        self.refresh()
        self.entry.focus_set()
        return 'break'

    def select_all(self, event=None):
        self.tree.selection_set(self.tree.get_children())
        return 'break'

    def copy_selected(self, event=None):
        selected = self.tree.selection()
        if not selected: return 'break'
        keys = [k for k, _, _ in self.columns]
        text = '\n'.join('\t'.join(str(self.visible[int(i)].get(k, '')) for k in keys)
                         for i in selected)
        self.clipboard_clear()
        self.clipboard_append(text)
        self.rows_label.set(f'Copied {len(selected)} row(s) to clipboard')
        return 'break'

    def export_csv(self):
        if not self.visible:
            messagebox.showinfo('No records', 'No visible rows to export. Change filters first.', parent=self)
            return
        path = filedialog.asksaveasfilename(parent=self, title='Export filtered table',
            defaultextension='.csv', filetypes=[('CSV UTF-8', '*.csv')],
            initialfile='SND_' + self.title.lower().replace(' ', '_').replace('&', 'and') + '_filtered.csv')
        if not path: return
        try:
            keys = [k for k, _, _ in self.columns]
            with Path(path).open('x', encoding='utf-8-sig', newline='') as fh:
                w = csv.writer(fh)
                w.writerow([label for _, label, _ in self.columns])
                for r in self.visible: w.writerow([r.get(key, '') for key in keys])
            messagebox.showinfo('CSV exported', f'{len(self.visible)} visible rows written to:\n{path}', parent=self)
        except FileExistsError:
            messagebox.showerror('File exists', 'Choose a new filename. Existing exports are never overwritten.', parent=self)
        except Exception as ex:
            messagebox.showerror('CSV error', str(ex), parent=self)


class ReferenceExplorer(ttk.Frame):
    def __init__(self, editor, parent):
        super().__init__(parent)
        self.editor = editor
        if not hasattr(editor.parser, '_snd_reference_data'):
            editor.parser._snd_reference_data = build_reference_data(editor.parser)
        self.data = editor.parser._snd_reference_data
        banner = ttk.Frame(self, padding=(8, 6))
        banner.pack(fill='x')
        ttk.Label(banner, text='Reference Explorer | v2.8', style='Section.TLabel').pack(side='left')
        ttk.Label(banner, text='READ-ONLY reference view • original IDs preserved • no edits until Review & Save',
                  style='Sub.TLabel').pack(side='right')
        self.book = ttk.Notebook(self)
        self.book.pack(fill='both', expand=True)
        self.pages = {}
        for title, rows in self.data.items():
            command = None
            if title in ('Equipment', 'Gear effects'):
                command = (lambda: self.editor.switch_tab('OT Equipment Studio'))
            elif title == 'Items & organs':
                command = (lambda: self.editor.switch_tab('Bulk Workshop'))
            elif title == 'Zombie receipts':
                command = (lambda: self.editor.switch_tab('Zombie Receipt Lab'))
            page = ReferenceGrid(self.book, title, rows, command)
            self.pages[title] = page
            self.book.add(page, text=f'{title}  ({len(rows)})')
        self.book.bind('<<NotebookTabChanged>>', self._tab_changed)
        # Main application owns Ctrl+F; avoid bind_all/unbind_all conflicts.
        # Destruction must not clear application-wide keyboard shortcuts.

    def _cleanup(self, event):
        pass

    def _tab_changed(self, *_):
        self.after_idle(lambda: self.pages[self.book.tab(self.book.select(), 'text').split('  (')[0]].entry.focus_set())

    def focus_search(self, event=None):
        selected = self.book.select()
        if not selected: return
        title = self.book.tab(selected, 'text').split('  (')[0]
        return self.pages[title].focus_search(event)
