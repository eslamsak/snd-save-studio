"""Desktop navigation and accessible quick-switch dialog.

No game data is read or modified by these presentation components.
"""
from __future__ import annotations
import tkinter as tk
from pathlib import Path
from tkinter import ttk

NAV_BG = '#101929'
NAV_PANEL = '#24203a'
NAV_ACTIVE = '#762d85'
NAV_FG = '#f2f4ff'
NAV_MUTED = '#aeb8d6'

# Named tabs are supplied by the host editor: no duplicate routing logic.
NAV_GROUPS = (
    ('START', ('Quick Add', 'Home', 'Review & Save')),
    ('EDIT YOUR SAVE', ('Gear Max', 'Bulk Workshop', 'Money & Materials', 'Skills & XP', 'Items & Gear')),
    ('PROGRESSION', ('Completion Audit', 'Zombie Receipt Lab', 'Story & Stats', 'Game Settings')),
    ('RESEARCH & ADVANCED', ('Advanced / Compare', 'Reference Explorer', 'OT Equipment Studio', 'Effects Library', 'Abilities (experimental flags)')),
)

NAV_CAPTIONS = {
    'Quick Add': 'Quick Add • loot forge',
    'Home': 'Overview',
    'Gear Max': 'Equipment • Gear Max',
    'Review & Save': 'Review & export',
    'OT Equipment Studio': 'Equipment Studio',
    'Bulk Workshop': 'Bulk edits',
    'Items & Gear': 'Items & equipment',
    'Money & Materials': 'Currency & organs',
    'Skills & XP': 'Skills & experience',
    'Reference Explorer': 'Reference Explorer',
    'Effects Library': 'Effects Library',
    'Zombie Receipt Lab': 'Zombie receipts',
    'Completion Audit': 'Progression studio',
    'Dungeon Timer': 'Dungeon timer',
    'Abilities (experimental flags)': 'Ability flags',
    'Story & Stats': 'Story & stats',
    'Game Settings': 'Game settings',
    'Advanced / Compare': 'Field Atlas & compare',
}

NAV_SEARCH_TEXT = {
    'Quick Add': 'add missing organs equipment forge unlock recipes receipts easy',
    'Home': 'home dashboard overview quick actions',
    'Gear Max': 'max all equipment skill levels mass edit rewarded gear multi select',
    'Review & Save': 'review validate save export backup changes',
    'OT Equipment Studio': 'equipment effects slots auto passive active missile shield gear',
    'Bulk Workshop': 'bulk mass edit organ drops items materials quantity',
    'Items & Gear': 'inventory equipment consumable item stats',
    'Money & Materials': 'organ money material energy scrap wallet',
    'Skills & XP': 'experience skills core levels xp',
    'Reference Explorer': 'search filter compare all equipment inventory ids',
    'Effects Library': 'skills effects descriptions trigger condition catalogue',
    'Zombie Receipt Lab': 'zombie rarity epic legendary receipts experimental',
    'Completion Audit': 'compare reference save missing organs progress story achievements inventory unlocked dungeon collection',
    'Dungeon Timer': 'dungeon timer levels time',
    'Abilities (experimental flags)': 'unlock ability actions flags',
    'Story & Stats': 'story missions gameplay statistics',
    'Game Settings': 'audio video gameplay system settings',
    'Advanced / Compare': 'raw data compare reports advanced gvas',
}


class NavigationSidebar(tk.Frame):
    """Collapsible, scrollable and keyboard-friendly navigation with visible grouping."""
    SIMPLE_TABS = frozenset({'Quick Add','Home','Review & Save','Gear Max','Bulk Workshop',
                            'Money & Materials','Skills & XP','Completion Audit'})

    def __init__(self, master, on_select, simple_mode=True, easy_mode_variable=None, on_toggle=None):
        super().__init__(master, width=238, bg=NAV_BG)
        self.pack_propagate(False)
        self._on_select = on_select
        self._buttons: dict[str, tk.Button] = {}
        self._icon_refs={}
        self._groups: dict[str, tuple[tk.Frame, tk.Button]] = {}
        self._tab_group = {tab: title for title, tabs in NAV_GROUPS for tab in tabs}
        self._active = 'Home'
        self._simple_mode=bool(simple_mode)
        self._on_toggle=on_toggle
        self._easy_mode_variable=easy_mode_variable
        label = tk.Label(self, text='WORKSPACES', bg=NAV_BG, fg=NAV_MUTED,
                         font=('Segoe UI', 9, 'bold'), anchor='w', padx=15, pady=12)
        label.pack(fill='x')
        container = tk.Frame(self, bg=NAV_BG)
        container.pack(fill='both', expand=True)
        self.canvas = tk.Canvas(container, bg=NAV_BG, highlightthickness=0, bd=0)
        scrollbar = ttk.Scrollbar(container, orient='vertical', command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right', fill='y')
        self.canvas.pack(side='left', fill='both', expand=True)
        self.inner = tk.Frame(self.canvas, bg=NAV_BG)
        self.window_id = self.canvas.create_window((0, 0), window=self.inner, anchor='nw')
        self.inner.bind('<Configure>', lambda _e:self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>', lambda e:self.canvas.itemconfig(self.window_id,width=e.width))
        self._make_sections()
        self.set_simple_mode(self._simple_mode)
        self._install_scroll_bindings()
        lower = tk.Frame(self, bg=NAV_PANEL, padx=12, pady=11)
        lower.pack(fill='x')
        if self._easy_mode_variable is not None:
            tk.Checkbutton(lower,text='Easy mode  •  fewer tools',variable=self._easy_mode_variable,
                           command=self._on_toggle,bg=NAV_PANEL,fg='#ffffff',selectcolor=NAV_BG,
                           activebackground=NAV_PANEL,activeforeground='#ffffff',
                           font=('Segoe UI',10,'bold'),anchor='w').pack(fill='x',pady=(0,8))
        tk.Label(lower, text='Ctrl+K  Switch workspace', bg=NAV_PANEL, fg='#d5e4f8',
                 font=('Segoe UI', 9), anchor='w').pack(fill='x')
        tk.Label(lower, text='Ctrl+R  Review edits     •     F1  Help', bg=NAV_PANEL, fg=NAV_MUTED,
                 font=('Segoe UI', 8), anchor='w').pack(fill='x', pady=(5,0))
        self.select('Home')

    def _make_sections(self):
        for i,(group, tabs) in enumerate(NAV_GROUPS):
            box = tk.Frame(self.inner, bg=NAV_BG)
            box.pack(fill='x', padx=7, pady=(0,4))
            head = tk.Button(box, text='', bg=NAV_BG, fg=NAV_MUTED, relief='flat', bd=0,
                             activebackground=NAV_PANEL, activeforeground='#ffffff', anchor='w',
                             cursor='hand2', padx=9, pady=8, font=('Segoe UI', 9, 'bold'))
            head.pack(fill='x')
            body=tk.Frame(box,bg=NAV_BG)
            self._groups[group]=(body,head)
            box._snd_group_name=group
            head.configure(command=lambda g=group:self.toggle(g))
            for tab in tabs:
                b=tk.Button(body, text=NAV_CAPTIONS.get(tab,tab),
                            font=('Segoe UI',10),relief='flat',bd=0,anchor='w',padx=17,pady=8,
                            cursor='hand2',bg=NAV_BG,fg=NAV_FG,
                            activebackground='#56324f',activeforeground='#ffffff',
                            command=lambda t=tab:self._on_select(t),takefocus=True)
                icon_name={
                    'Quick Add':'items','Home':'home','Review & Save':'review','Gear Max':'gear','Bulk Workshop':'bulk',
                    'Money & Materials':'wallet','Skills & XP':'skills','Items & Gear':'items',
                    'Completion Audit':'completion','Zombie Receipt Lab':'receipts','Story & Stats':'story',
                    'Game Settings':'settings','Advanced / Compare':'atlas','Reference Explorer':'compare',
                    'OT Equipment Studio':'gear','Effects Library':'effects',
                    'Abilities (experimental flags)':'skills'
                }.get(tab,'file')
                path=Path(__file__).resolve().parents[1]/'data'/'ui'/'icons'/f'{icon_name}_28.png'
                try:
                    icon=tk.PhotoImage(file=str(path))
                    self._icon_refs[tab]=icon
                    b.configure(image=icon,compound='left',anchor='w',padx=10)
                except (tk.TclError,OSError):pass
                b.pack(fill='x',pady=1)
                self._buttons[tab]=b
            self._set_group(group,i<2)

    def set_simple_mode(self, enabled):
        """Apply a compact navigation without removing or disabling advanced functionality."""
        self._simple_mode=bool(enabled)
        boxes=list(self.inner.winfo_children())
        for box in boxes:
            group=getattr(box,'_snd_group_name',None)
            if group is None:continue
            body,header=self._groups[group]
            for b in list(body.winfo_children()):b.pack_forget()
            visible=[tab for grp,tabs in NAV_GROUPS if grp==group for tab in tabs
                     if not enabled or tab in self.SIMPLE_TABS]
            if not visible:
                box.pack_forget()
                continue
            for tab in visible:
                self._buttons[tab].pack(fill='x',pady=1)
            # Keep stable group order when switching modes.
            box.pack_forget()
        for box in boxes:
            group=getattr(box,'_snd_group_name',None)
            if group is not None:
                visible=[tab for grp,tabs in NAV_GROUPS if grp==group for tab in tabs
                         if not enabled or tab in self.SIMPLE_TABS]
                if visible:box.pack(fill='x',padx=7,pady=(0,4))
        if self._active in self._buttons and (not enabled or self._active in self.SIMPLE_TABS):
            self.select(self._active)

    def _set_group(self,group,expanded):
        body,header=self._groups[group]
        if expanded:body.pack(fill='x')
        else:body.pack_forget()
        header.configure(text=f'{"▾" if expanded else "▸"}   {group}')

    def toggle(self,group):
        body,_=self._groups[group]
        self._set_group(group,not bool(body.winfo_manager()))

    def select(self,tab):
        self._active=tab
        if tab in self._tab_group:
            group=self._tab_group[tab]
            body,_=self._groups[group]
            if not body.winfo_manager():self._set_group(group,True)
        for key,button in self._buttons.items():
            active=(key==tab)
            button.configure(bg=NAV_ACTIVE if active else NAV_BG,
                             fg='#ffffff' if active else NAV_FG,
                             font=('Segoe UI',10,'bold' if active else 'normal'))
        # Don't auto-scroll unless selected button is actually out of the viewport.
        self.after_idle(lambda:self._ensure_visible(tab))

    def _ensure_visible(self,tab):
        b=self._buttons.get(tab)
        if not b or not b.winfo_exists():return
        try:
            cy=b.winfo_rooty()-self.inner.winfo_rooty()
            full=max(1,self.inner.winfo_height())
            upper=self.canvas.yview()[0]*full; lower=upper+self.canvas.winfo_height()
            if cy<upper+5:self.canvas.yview_moveto(max(0,(cy-10)/full))
            elif cy+b.winfo_height()>lower-5:
                self.canvas.yview_moveto(min(1,(cy+b.winfo_height()-self.canvas.winfo_height()+10)/full))
        except tk.TclError:pass

    def set_staged(self,count):
        review=self._buttons.get('Review & Save')
        if review:
            review.configure(text=f'Review & export   ({count})' if count else 'Review & export')

    def _install_scroll_bindings(self):
        # Bind the navigation's own widgets, not bind_all, so equipment tables keep wheel scrolling.
        def wheel(e):
            self.canvas.yview_scroll(-int(e.delta/120) if e.delta else 0,'units')
            return 'break'
        def linux_up(_):self.canvas.yview_scroll(-1,'units');return 'break'
        def linux_down(_):self.canvas.yview_scroll(1,'units');return 'break'
        def recurse(widget):
            widget.bind('<MouseWheel>',wheel,add='+')
            widget.bind('<Button-4>',linux_up,add='+')
            widget.bind('<Button-5>',linux_down,add='+')
            for c in widget.winfo_children():recurse(c)
        recurse(self.inner)
        recurse(self.canvas)


class ScreenSwitcher(tk.Toplevel):
    """Local command palette: type a screen name, press Enter."""
    def __init__(self, master, on_select, current):
        super().__init__(master)
        self.title('Go to workspace')
        self.geometry('550x465')
        self.minsize(440,350)
        self.transient(master)
        self._on_select=on_select
        self.results=[]
        self.query=tk.StringVar()
        self.configure(bg='#f3f6fb')
        box=ttk.Frame(self,padding=18);box.pack(fill='both',expand=True)
        ttk.Label(box,text='Go to workspace',style='Section.TLabel').pack(anchor='w',pady=(0,4))
        ttk.Label(box,text='Search tools, equipment, skills or settings. Press Enter to open.',style='Sub.TLabel').pack(anchor='w',pady=(0,12))
        self.search=ttk.Entry(box,textvariable=self.query,font=('Segoe UI',12))
        self.search.pack(fill='x',pady=(0,9))
        self.listbox=tk.Listbox(box,activestyle='none',font=('Segoe UI',11),height=13,
                                selectbackground=NAV_ACTIVE,selectforeground='white',
                                bg='white',fg='#172b49',bd=1,relief='solid',exportselection=False)
        self.listbox.pack(fill='both',expand=True)
        self.query.trace_add('write',lambda *_:self.refresh())
        self.search.bind('<Return>',self.choose)
        self.search.bind('<Down>',lambda e:(self.listbox.focus_set(),self.listbox.selection_set(0),'break')[2])
        self.listbox.bind('<Return>',self.choose)
        self.listbox.bind('<Double-1>',self.choose)
        self.bind('<Escape>',lambda e:self.destroy())
        self.refresh()
        self.search.focus_set()
        self.grab_set()

    def refresh(self):
        tokens=self.query.get().lower().split()
        self.results=[t for _,tabs in NAV_GROUPS for t in tabs
                      if all(q in (t+' '+NAV_CAPTIONS.get(t,'')+' '+NAV_SEARCH_TEXT.get(t,'')).lower() for q in tokens)]
        self.listbox.delete(0,'end')
        for t in self.results:self.listbox.insert('end',NAV_CAPTIONS.get(t,t))
        if self.results:self.listbox.selection_set(0)

    def choose(self,event=None):
        selection=self.listbox.curselection()
        if selection and selection[0]<len(self.results):
            target=self.results[selection[0]]
            self.destroy()
            self._on_select(target)
        return 'break'
