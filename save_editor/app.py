#!/usr/bin/env python3
"""
Stupid Never Dies — SND Save Studio v3.6.0
Uses the verified snd_core.py AES-256-ECB, MD5->UE-StrCrc32 DataHash, and UE 5.4 GVAS v3 engine.
"""
from __future__ import annotations
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from pathlib import Path
from .core.snd_descriptions import equipment_info, equipment_for_path, equipment_field_description, effect_info
from .core.gear_effects_lab import apply_effect_plans, get_effect_specs, EffectSpec
from .ui.gear_lab_ui import GearLabPage
from .ui.gear_max_ui import GearMaxPage
from .ui.effects_browser_ui import EffectsBrowser
from .ui.field_atlas_ui import FieldAtlas
from .ui.completion_audit_ui import CompletionAuditPage
from .ui.quick_add_ui import QuickAddPage
from .core.field_atlas import field_status, validate_edit
from .ui.bulk_workshop_ui import BulkWorkshop
from .ui.zombie_receipts_ui import ZombieReceiptsPage
from .ui.reference_explorer_ui import ReferenceExplorer
from .ui.workspace_shell import NavigationSidebar, ScreenSwitcher
from .ui.preferences import read_preferences, write_preferences

from .core.safe_io import write_verified_new_copy, assert_source_unchanged
from .core.snd_core import (
    unwrap, wrap, InnerParser, SaveError, require, encode_value,
    apply_changes, map_key_context, is_protected_identifier,
    existing_unlocks, append_known_unlocks, KNOWN_UNLOCK_TAGS,
    report_for_save
)

VERSION = '3.6.0'  # visual navigation and safer copy-first workflow

TAB_DASHBOARD = 'Home'
TAB_QUICK_ADD = 'Quick Add'
TAB_REFERENCE = 'Reference Explorer'
TAB_WALLET    = 'Money & Materials'
TAB_SKILLS    = 'Skills & XP'
TAB_INVENTORY = 'Items & Gear'
TAB_GEAR_MAX = 'Gear Max'
TAB_GEAR_LAB  = 'OT Equipment Studio'
TAB_EFFECTS = 'Effects Library'
TAB_BULK = 'Bulk Workshop'
TAB_ZOMBIE = 'Zombie Receipt Lab'
TAB_ABILITIES = 'Abilities (experimental flags)'
TAB_STORY     = 'Story & Stats'
TAB_SETTINGS  = 'Game Settings'
TAB_COMPLETION = 'Completion Audit'
TAB_RAW       = 'Advanced / Compare'
TAB_REVIEW    = 'Review & Save'

ALL_TABS = (
    TAB_DASHBOARD,
    TAB_QUICK_ADD,
    TAB_REFERENCE,
    TAB_WALLET,
    TAB_SKILLS,
    TAB_INVENTORY,
    TAB_GEAR_MAX,
    TAB_GEAR_LAB,
    TAB_BULK,
    TAB_ZOMBIE,
    TAB_EFFECTS,
    TAB_ABILITIES,
    TAB_STORY,
    TAB_SETTINGS,
    TAB_COMPLETION,
    TAB_RAW,
    TAB_REVIEW,
)

ACTION_TAG_INFO = {
    'StoryProgress.Unlock.DullahanAttachHead': ('Dullahan head attachment', 'Observed in a later save. Experimental; does not complete the story.'),
    'StoryProgress.Unlock.KOM2SecondBattle': ('KOM2 second battle', 'Observed in a later save. Experimental; dependent story records may be required.'),
    'StoryProgress.Unlock.BiteAction': (
        'Bite Action',
        'Bite action: a progression record that may enable biting weakened enemies.'
    ),
    'StoryProgress.Unlock.ZombieSkillAction': (
        'Zombie Skills',
        'Zombie Skill action: game activation requires testing.'
    ),
    'StoryProgress.Unlock.RideCleaner': (
        'Ride Cleaner',
        'Cleaner riding: this flag is recorded in your save, not proven active.'
    ),
    'StoryProgress.Unlock.InstantSkillAction': (
        'Instant Skills',
        'Instant Skill action: may also require other progression conditions.'
    ),
    'StoryProgress.Unlock.EnemyEXAttack': (
        'Enemy EX Attack',
        'Enemy EX Attack: adding the record is experimental.'
    ),
    'StoryProgress.Unlock.DavyBurstAction': (
        'Davy Burst',
        'Davy Burst action: adding the record is experimental.'
    ),
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_game_running() -> bool:
    if os.name != 'nt':
        return False
    try:
        r = subprocess.run(
            ['tasklist', '/FO', 'CSV', '/NH'],
            capture_output=True, text=True, timeout=8,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        )
        require(r.returncode == 0, 'Could not inspect running processes; refusing live replacement.')
        return any(
            'stupidneverdies.exe' in line.lower() or 'stupidneverdies-win64-shipping.exe' in line.lower()
            for line in r.stdout.splitlines()
        )
    except Exception as e:
        raise SaveError(f'Cannot verify game is closed: {e}')


def find_saves() -> list[Path]:
    bases = []
    local = os.environ.get('LOCALAPPDATA')
    if local:
        bases.extend([
            Path(local) / 'StupidNeverDies' / 'Saved' / 'SaveGames',
            Path(local) / 'Romeo' / 'Saved' / 'SaveGames',
        ])
    for letter in ('E', 'C', 'D', 'F', 'G'):
        bases.append(Path(f'{letter}:/Stupid Never Dies/StupidNeverDies/Saved/SaveGames'))
        bases.append(Path(f'{letter}:/StupidNeverDies/StupidNeverDies/Saved/SaveGames'))
    bases.append(Path.cwd())
    found = []
    for root in bases:
        if not root.exists():
            continue
        try:
            candidates = [
                root / 'SlotData00.sav',
                root / 'SystemData.sav',
                *root.glob('*/SlotData00.sav'),
                *root.glob('*/SystemData.sav'),
            ]
            for c in candidates:
                if c.is_file() and c.resolve() not in [x.resolve() for x in found]:
                    found.append(c)
        except OSError:
            pass
    return sorted(found, key=lambda x: x.stat().st_mtime, reverse=True)


def human_words(name: str) -> str:
    name = re.sub(r'(?:^|[_\s]+)([A-Za-z])', lambda m: m.group(1).upper(), name)
    name = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', name)
    return (
        name.replace('Gaikotsu', 'Skeleton')
            .replace('Bigfoot', 'Bigfoot')
            .replace('Davy Burst', 'Davy Burst')
    )


def short_tag(s: str) -> str:
    if not s:
        return ''
    raw = s.rsplit('=', 1)[-1].strip() if '=' in s else s.strip()
    if raw == 'None':
        return 'None'
    if raw.startswith('ERmo') and '::' in raw:
        return human_words(raw.rsplit('::', 1)[-1])
    if raw.startswith('Inventory.Money.Organs.'):
        rest = raw.split('Inventory.Money.Organs.', 1)[1].split('.')
        rank = rest[0].lower() if rest else ''
        beast = rest[1] if len(rest) > 1 else 'Unknown'
        variant = f' (Tier {rest[2]})' if len(rest) > 2 else ''
        return f'{human_words(beast)} Organ [{rank.capitalize()}]{variant}'
    if raw.startswith('Inventory.Money.'):
        return human_words(raw.split('Inventory.Money.', 1)[1])
    if raw.startswith('Inventory.'):
        rest = raw.split('Inventory.', 1)[1].split('.')
        cat = rest[0].lower()
        if cat == 'sound' and len(rest) > 1:
            return f'Sound Track — {human_words(rest[-1])}'
        if cat in ('bear', 'pinbadge', 'tinbadge'):
            kind = {'bear': 'Bear Collectible', 'pinbadge': 'Pin Badge', 'tinbadge': 'Tin Badge'}[cat]
            return f'{kind} — {" ".join(rest[1:])}'
        return ' / '.join(human_words(x) for x in rest)
    if raw.startswith('Player.Equipment.'):
        rest = raw.split('Player.Equipment.', 1)[1].split('.')
        return f'{human_words(rest[-1])} ({human_words(rest[0])})' if len(rest) > 1 else human_words(rest[-1])
    if raw.startswith('Character.Enemy.'):
        rest = raw.split('Character.Enemy.', 1)[1].split('.')
        creature = rest[0] if rest else 'Enemy'
        rank = rest[1] if len(rest) > 1 else ''
        special = rest[2] if len(rest) > 2 else ''
        if special and special.lower() not in (('weak' + creature).lower(), ('elite' + creature).lower()):
            creature = special
        return f'{human_words(creature)}' + (f' ({rank.capitalize()})' if rank else '')
    if raw.startswith('LevelUpReceipt.Receipt.'):
        rest = raw.split('LevelUpReceipt.Receipt.', 1)[1].split('.')
        return f'Zombie Skill — {human_words(rest[0])}'
    return human_words(raw.split('.')[-1].split('::')[-1])


def extract_last_tag(ctx: str) -> str:
    tokens = [x.strip() for x in ctx.split(' | ') if x.strip()]
    tags = []
    for t in tokens:
        m = re.search(r'TagName=([^,|]+)', t)
        if m:
            tags.append(m.group(1).strip())
    if tags:
        return tags[-1]
    return tokens[-1] if tokens else ''


def classify_node(parser: InnerParser, node, ctx: str) -> tuple[str, str, str, str]:
    """
    Returns (tab_name, sub_group, friendly_name, description) for any editable node.
    """
    p = node.path
    ident = extract_last_tag(ctx)
    ident_name = short_tag(ident)

    # 1. Wallet & Materials (Held PlayerInventory Money & Organs)
    if p.startswith('Data.GameProgress.PlayerInventory.ConsumableItems') and node.name == 'value' and p.endswith('.value'):
        if 'Inventory.Money.' in ident or 'ERmoInventoryItemType::Money' in ctx:
            sub = 'Main Currency' if ident in ('Inventory.Money.Energy', 'Inventory.Money.Scrap') else 'Monster Organs & Materials'
            explanation = ('Your current Energy balance. Enter the total you want, not an amount to add.'
                           if ident == 'Inventory.Money.Energy' else
                           'Your current Scrap balance. Enter the total you want, not an amount to add.'
                           if ident == 'Inventory.Money.Scrap' else
                           'How much of this material you currently own. Enter the new total.')
            return (TAB_WALLET, sub, ident_name or 'Currency / Material', explanation)
        sub = 'Collectibles (Bears / Badges / Sound)' if any(k in ident.lower() for k in ('bear', 'badge', 'sound')) else 'Consumable Items'
        return (
            TAB_INVENTORY,
            sub,
            ident_name or 'Inventory Item',
            f'How many {ident_name} you currently own. This changes an existing item count, NOT the chance of finding another one. Internal ID: {ident}.'
        )

    # 2. Equipment & Loadout in PlayerInventory
    if 'Data.GameProgress.PlayerInventory.EquipmentItems[' in p:
        info = equipment_field_description(parser, node)
        if info:
            sub, friendly, description = info
            return (TAB_INVENTORY, sub, friendly, description)

    if p == 'Data.GameProgress.PlayerInventory.BearTag.TagName':
        return (TAB_INVENTORY, 'Loadout & Presets', 'Equipped Bear Tag', 'The Bear collectible selected for your loadout. This is an item ID, not the number of Bears you own; changing it could select a different Bear.')

    if p.startswith('Data.GameProgress.BodyHackPresetProgress.'):
        return (TAB_INVENTORY, 'Loadout & Presets', f'BodyHack — {human_words(node.name)}', 'A saved Body Hack preset record. Its relationship to the active equipment loadout has not been tested; do not treat it as an additional skill slot.')

    # 3. Skills, Cores & XP
    if p == 'Data.GameProgress.PlayerGrow.TotalExp':
        return (TAB_SKILLS, 'Player Level & XP', 'Total Player EXP', 'Recorded player experience. Raising this does not automatically unlock abilities.')

    if 'Data.GameProgress.PlayerGrow.CoreSkillGrowData[' in p:
        m = re.search(r'CoreSkillGrowData\[(\d+)\]', p)
        idx = int(m.group(1)) if m else 0
        style_node = parser.pathmap.get(f'Data.GameProgress.PlayerGrow.CoreSkillGrowData[{idx}].StyleId')
        style_str = short_tag(style_node.value) if (style_node and style_node.value) else 'None'
        enemy_node = parser.pathmap.get(f'Data.GameProgress.PlayerGrow.CoreSkillGrowData[{idx}].EnemyTribeTag.TagName')
        creature = short_tag(str(enemy_node.value)) if enemy_node and enemy_node.value else (ident_name or f'Core #{idx + 1}')
        if node.name == 'TotalExp':
            return (TAB_SKILLS, 'Enemy Core XP & Bites', f'{creature} — Core EXP', f'Saved experience associated with the {creature} core (Style: {style_str}). More points do not automatically grant a new core or ability.')
        if node.name == 'BiteCounter':
            return (TAB_SKILLS, 'Enemy Core XP & Bites', f'{creature} — Core Bite Counter', f'How many core bites are recorded for {creature} (Style: {style_str}). This is a progress counter, not a drop-rate or rarity multiplier.')
        return (TAB_SKILLS, 'Enemy Core XP & Bites', f'{creature} — {human_words(node.name)}', f'Core skill growth property ({p}).')

    if 'Data.GameProgress.PlayerGrow.BiteCount[' in p and node.name == 'value':
        return (TAB_SKILLS, 'Enemy Bite Records', f'Total Bites — {ident_name}', f'Your recorded number of bites against {ident_name}. This does not cause cores to appear more often.')

    if 'Data.GameProgress.PlayerGrow.CoreBiteCount[' in p and node.name == 'value':
        return (TAB_SKILLS, 'Enemy Bite Records', f'Core Bites — {ident_name}', f'Your recorded core-bite count for {ident_name}. It does not raise the probability of exposing an enemy core.')

    if p.startswith('Data.GameProgress.DungeonResult.GrowUpData.'):
        if node.name in ('PlayerLevel', 'PlayerExp'):
            return (TAB_SKILLS, 'Dungeon Growth Snapshot', f'Last Run — {human_words(node.name)}', f'Recorded {node.name} in the latest dungeon growth summary.')
        if 'StyleDatas[' in p or 'InstantSkillDatas[' in p:
            kind_lbl = 'Style Growth' if 'StyleDatas[' in p else 'Instant Skill Growth'
            return (TAB_SKILLS, 'Dungeon Growth Snapshot', f'{kind_lbl} ({ident_name}) — {human_words(node.name)}', 'Result recorded from a previous dungeon run; may not change current active skills.')

    # 4. Story, Quests, Dungeon & Career Stats
    if p == 'Data.GameProgress.StoryProgress.ProgressCount.MainNumber':
        return (TAB_STORY, 'Story Progression', 'Main Story Progress Number', 'Controls recorded story progression. Changing it may skip or break missions; avoid unless you have a tested value.')

    if 'Data.GameProgress.StoryProgress.FlagCounts[' in p and node.name == 'value':
        return (TAB_STORY, 'Story Progress Flags (advanced)', f'Flag — {ident}', f'Story flag counter for {ident} (0 = inactive, 1+ = triggered).')

    if p.startswith('Data.GameProgress.DavyTaskProgress.'):
        return (TAB_STORY, 'Missions & Dungeon State', f'Davy Task — {human_words(node.name)}', 'A recorded Davy mission value. Where this field represents rerolls, it changes how many are stored—not the quality of the mission rewards.')

    if p.startswith('Data.GameProgress.DungeonProgress.'):
        return (TAB_STORY, 'Missions & Dungeon State', f'Dungeon — {human_words(node.name)}', 'A saved dungeon-progress value. Changing it may affect checkpoints or missions.')

    if p.startswith('Data.GameProgress.DungeonResult.DetailData.') and node.name in ('LimitTime','ClearTime','AddTime'):
        return (TAB_STORY, 'Previous run timing (history)', f'Last dungeon — {human_words(node.name)}', 'A HISTORICAL run-result number in seconds. Changing it does not establish a longer countdown in future runs. Use the runtime Unlimited Time mod for the live countdown.')
    if p.startswith('Data.GameProgress.DungeonResult.'):
        return (TAB_STORY, 'Previous Dungeon Results (history)', f'Last Run — {ident_name + " — " if ident_name else ""}{human_words(node.name)}', 'Recorded result from a previous dungeon run; not necessarily a live character stat.')

    if p.startswith('Data.GameStats.'):
        if 'GameStatsIntParamList[' in p or 'GameStatsFloatParamList[' in p:
            return (TAB_STORY, 'Career Statistics', f'Stat — {ident_name}', f'Recorded career statistic ({ident}).')
        if 'StyleSkillCounts' in p or 'StyleSkillUseCounts' in p or 'ZombieSkillCounts' in p or 'InstantSkillCounts' in p or 'InstantSkillUseCounts' in p:
            return (TAB_STORY, 'Skill Usage Statistics', f'Skill Stat — {ident_name} ({human_words(node.name)})', f'Recorded skill count/usage statistic ({ctx}).')
        return (TAB_STORY, 'Career Statistics', f'Stat — {ident_name} ({human_words(node.name)})', f'Recorded statistic ({p}).')

    # 5. System Settings (SystemData.sav) & Save Metadata
    if p.startswith('Data.GameOption.SoundManagerConfig.'):
        return (TAB_SETTINGS, 'Audio Volumes', human_words(node.name), 'Volume setting: 0 means muted; 0.5 means 50%; 1.0 means full volume. The editor accepts 0–1 only.')
    if p.startswith('Data.GameOption.GameConfig.CameraData.'):
        dev = 'Controller' if 'Controller' in p else 'Mouse'
        return (TAB_SETTINGS, 'Camera & Controls', f'{dev} — {human_words(node.name)}', f'How fast the camera responds to {dev.lower()} movement. A bigger saved number usually means faster movement; the exact game range is not confirmed.')
    if p.startswith('Data.GameOption.GameConfig.'):
        return (TAB_SETTINGS, 'Gameplay & HUD Options', human_words(node.name), f'Game configuration setting ({p}).')
    if p.startswith('Header.') or p == 'SteamID':
        return (TAB_SETTINGS, 'Save File Header & Steam ID', human_words(node.name), f'Save container metadata ({p}).')

    if p.startswith('Data.GameProgress.TabletMenuProgress.'):
        return (TAB_STORY, 'Collection & Tablet Menu', f'{ident_name or human_words(node.name)} — {human_words(node.name)}', 'A recorded value in the tablet/collection menu. Not necessarily a gameplay unlock.')
    if p.startswith('Data.GameProgress.BgmMenuProgress.') or p.startswith('Data.GameProgress.DungeonBattleBGMPlaylist.'):
        return (TAB_STORY, 'Music & Sound Records', f'{ident_name or human_words(node.name)} — {human_words(node.name)}', 'A recorded music/menu value, not a game currency.')
    if p.startswith('Data.GameProgress.JuliaPresentProgress.'):
        return (TAB_STORY, 'Julia Gifts & Hearts', f'{ident_name or human_words(node.name)} — {human_words(node.name)}', 'Julia gift or heart-related progress; gameplay effect is unverified.')
    if p.startswith('Data.GameProgress.PersistentGrowProgress.'):
        return (TAB_SKILLS, 'Persistent Growth Records', f'{ident_name or human_words(node.name)} — {human_words(node.name)}', 'A stored permanent-growth record; not necessarily spendable XP.')
    if p.startswith('Data.GameProgress.CommonMenuProgress.'):
        return (TAB_STORY, 'Interface Menu Records', human_words(node.name), 'A saved menu preference, not character progression.')
    research_sections={'EnemyFirstAppearFinishedFlags':'Monster discovery','LevelUpReceiptProgress':'Level-up receipts','ZombieSkillShopProgress':'Zombie skill shop','WishListProgress':'Wishlist','EquipmentBadgeProgress':'Equipment badges','BearCosmeticsProgress':'Bear cosmetics','EncyclopediaProgress':'Encyclopedia','TipsProgress':'Tutorial records'}
    for key,label in research_sections.items():
        if p.startswith('Data.GameProgress.'+key+'.'):
            return (TAB_STORY,label,f'{ident_name or human_words(node.name)} — {human_words(node.name)}','Observed progression/collection record; unlock semantics and allowed values are not yet verified.')
    return (TAB_STORY, 'Unclassified Progress (advanced)' , f'{human_words(node.name)} ({ident_name})' if ident_name else human_words(node.name), 'This value exists in the save, but we have not established what changes in-game. Changing it may not do what its name suggests.')


class CompleteSaveEditor(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f'SND Save Studio  •  v{VERSION}  •  Loot Workshop • Experimental Beta')
        self.geometry('1320x840')
        self.minsize(1020, 700)
        self._prefs = read_preferences()
        self.ui_font_size = self._prefs['font_size']
        self.high_contrast = tk.BooleanVar(value=self._prefs['high_contrast'])
        self.compact_tables = tk.BooleanVar(value=self._prefs['compact_tables'])
        self.easy_mode = tk.BooleanVar(value=self._prefs['easy_mode'])
        self.configure(background='#f5f6fb')
        self._ui_icons={}  # Tk PhotoImage references retained for every visible icon

        # State
        self.file: Path | None = None
        self.raw: bytes | None = None
        self.wrapper = None
        self.plain: bytes | None = None
        self.parser: InnerParser | None = None
        self.header: dict | None = None
        self.source_hash: str | None = None

        self.changes: dict[str, object] = {}
        self.added_tags: list[str] = []
        self.gear_effect_plans: dict[int,list[EffectSpec]] = {}
        self.gear_plan_permissions: dict[int,dict] = {}  # experimental scope, guarded again during final save
        self.pending_library_effect = None
        self.quick_page = None
        self.tab_gear_lab = TAB_GEAR_LAB
        self.tab_review = TAB_REVIEW

        self.active_tab = tk.StringVar(value=TAB_DASHBOARD)
        self.search_var = tk.StringVar()
        self.subfilter_var = tk.StringVar(value='All')
        self.amount_var = tk.StringVar()
        self.status_var = tk.StringVar(value='Welcome! Click "Find My Save" or "Open Save..." to load SlotData00.sav or SystemData.sav.')
        self.show_readonly_var = tk.BooleanVar(value=False)
        self.allow_protected_var = tk.BooleanVar(value=False)
        self.row_count_var = tk.StringVar(value='')
        self.selected_title_var = tk.StringVar(value='No field selected')
        self.selected_desc_var = tk.StringVar(value='Click any row in the table above to inspect and edit its value.')

        self.table_rows: dict[str, tuple] = {}
        self.selected_node = None
        self.selected_label = ''

        self._search_after = None
        self._init_styles()
        self._build_shell()
        self.search_var.trace_add('write', self._schedule_search_refresh)
        self.after(150, self._auto_detect_banner)
        self._bind_accessibility_shortcuts()
        self._apply_initial_appearance()
        self.protocol('WM_DELETE_WINDOW', self._close_editor)

    def _init_styles(self):
        st = ttk.Style(self)
        if 'clam' in st.theme_names():
            st.theme_use('clam')
        st.configure('TFrame', background='#f5f6fb')
        st.configure('Card.TFrame', background='#ffffff')
        st.configure('TEntry',padding=(7,6))
        st.configure('TCombobox',padding=(5,5))
        st.configure('TLabelframe',background='#f5f6fb',borderwidth=1,relief='solid')
        st.configure('TLabelframe.Label',background='#f5f6fb',foreground='#693c68',font=('Segoe UI',10,'bold'))
        st.configure('TLabel', background='#f5f6fb', foreground='#1e293b', font=('Segoe UI', 10))
        st.configure('Hero.TLabel', background='#0f172a', foreground='#f8fafc', font=('Segoe UI', 18, 'bold'))
        st.configure('HeroSub.TLabel', background='#0f172a', foreground='#94a3b8', font=('Segoe UI', 10))
        st.configure('Section.TLabel', background='#f5f6fb', foreground='#0f172a', font=('Segoe UI', 14, 'bold'))
        st.configure('Sub.TLabel', background='#f5f6fb', foreground='#475569', font=('Segoe UI', 10))
        st.configure('TButton', font=('Segoe UI', 10), padding=(10, 6))
        st.configure('Nav.TButton', font=('Segoe UI', 10), anchor='w', padding=(11, 5))
        st.configure('NavActive.TButton', foreground='#ffffff', background='#762d85', font=('Segoe UI', 10, 'bold'), anchor='w', padding=(11, 5))
        st.map('NavActive.TButton', background=[('active', '#572166')])
        st.configure('Accent.TButton', foreground='#ffffff', background='#762d85', font=('Segoe UI', 10, 'bold'), padding=(12, 7))
        st.map('Accent.TButton', background=[('active', '#572166')])
        st.configure('Experiment.TButton', foreground='#12315a',background='#dfebfc',
                     font=('Segoe UI',10,'bold'),padding=(10,7))
        st.map('Experiment.TButton', background=[('active','#c4dafa')])
        st.configure('SafeCopy.TButton', foreground='#ffffff', background='#176f59', font=('Segoe UI', 11, 'bold'), padding=(15, 11))
        st.map('SafeCopy.TButton', background=[('active','#125a49')])
        st.configure('Danger.TButton', foreground='#7b2c2c', background='#ffeded', font=('Segoe UI',10), padding=(10,7))
        st.map('Danger.TButton', background=[('active','#ffdfdf')])
        st.configure('Success.TButton', foreground='#ffffff', background='#15803d', font=('Segoe UI', 10, 'bold'), padding=(12, 7))
        st.map('Success.TButton', background=[('active', '#166534')])
        st.configure('Quick.TButton', font=('Segoe UI', 9, 'bold'), padding=(8, 4))
        st.configure('Treeview', rowheight=32, font=('Segoe UI', 10), background='#ffffff', fieldbackground='#ffffff')
        st.configure('Treeview.Heading', font=('Segoe UI', 10, 'bold'), background='#e2e8f0', foreground='#0f172a')
        st.configure('Reference.Treeview', rowheight=34, font=('Segoe UI', 10), background='#ffffff', fieldbackground='#ffffff', foreground='#172033')
        st.configure('Reference.Treeview.Heading', font=('Segoe UI', 10, 'bold'), background='#dae3ef', foreground='#0f172a')
        st.map('Reference.Treeview', foreground=[('selected','#ffffff')], background=[('selected','#a82b80')])

    def _build_shell(self):
        # Minimal header: save actions remain visible; seldom-used controls live
        # in a discoverable File or Appearance menu.
        top = tk.Frame(self, bg='#101929', padx=17, pady=12)
        top.pack(fill='x')
        tk.Label(top, text='SND', bg='#762d85', fg='white', font=('Segoe UI', 16, 'bold'),
                 padx=10, pady=5).pack(side='left')
        titlebox = tk.Frame(top, bg='#101929')
        titlebox.pack(side='left', padx=(12,0))
        tk.Label(titlebox, text='SAVE STUDIO', bg='#101929', fg='#f1f6ff',
                 font=('Segoe UI', 17, 'bold')).pack(anchor='w')
        tk.Label(titlebox, text=f'v{VERSION}  |  Offline  |  Changes are staged, never silently saved',
                 bg='#101929', fg='#cfb4ce',font=('Segoe UI',9)).pack(anchor='w')

        actions = tk.Frame(top,bg='#101929')
        actions.pack(side='right')
        ttk.Button(actions,text='Find save',command=self.find_file).pack(side='left',padx=4)
        ttk.Button(actions,text='Open save…',style='Accent.TButton',command=self.open_file).pack(side='left',padx=4)
        self._file_menu = tk.Menu(self,tearoff=False)
        self._file_menu.add_command(label='Create verified backup',command=self.backup_now)
        self._file_menu.add_command(label='Restore from backup…',command=self.restore_backup)
        self._file_menu.add_separator()
        self._file_menu.add_command(label='Open save…     Ctrl+O',command=self.open_file)
        self._appearance_menu = tk.Menu(self,tearoff=False)
        self._appearance_menu.add_command(label='Increase text size     Ctrl++',command=lambda:self.adjust_text_size(1))
        self._appearance_menu.add_command(label='Decrease text size    Ctrl+−',command=lambda:self.adjust_text_size(-1))
        self._appearance_menu.add_command(label='Reset text size           Ctrl+0',command=lambda:self.adjust_text_size(10-self.ui_font_size))
        self._appearance_menu.add_separator()
        self._appearance_menu.add_checkbutton(label='High-contrast tables',variable=self.high_contrast,command=self.apply_table_contrast)
        self._appearance_menu.add_checkbutton(label='Compact table rows',variable=self.compact_tables,command=self.apply_table_density)
        self._appearance_menu.add_separator()
        self._appearance_menu.add_command(label='Getting started guide',command=self.show_getting_started)
        self._appearance_menu.add_command(label='Keyboard shortcuts    F1',command=self.show_keyboard_help)
        self._file_menu.add_separator()
        self._file_menu.add_cascade(label='Appearance and help',menu=self._appearance_menu)
        ttk.Button(actions,text='Menu  ▾',command=lambda:self._popup_menu(self._file_menu,actions)).pack(side='left',padx=4)


        infobar = tk.Frame(self,bg='#eaeaf6',padx=17,pady=9,highlightthickness=1,highlightbackground='#d3dff1')
        infobar.pack(fill='x')
        self.file_banner_lbl = tk.Label(infobar,text='No save loaded. Open SlotData00.sav or SystemData.sav to begin.',
            bg='#eaeaf6',fg='#313264',font=('Segoe UI',10,'bold'),anchor='w')
        self.file_banner_lbl.pack(side='left',fill='x',expand=True)
        self.pending_badge_lbl = tk.Label(infobar,text='No pending changes',
            bg='#eaeaf6',fg='#525299',font=('Segoe UI',10,'bold'))
        self.pending_badge_lbl.pack(side='right',padx=(10,0))

        # Main Split Area (Left Sidebar + Right Workspace)
        middle = ttk.Frame(self, padding=(11, 9, 11, 6))
        middle.pack(fill='both', expand=True)

        # Collapsible, scrollable navigation. Advanced tools stay available without
        # forcing 15 full-height buttons into a small laptop window.
        self.sidebar = NavigationSidebar(middle, self.switch_tab, simple_mode=self.easy_mode.get(),
                                         easy_mode_variable=self.easy_mode, on_toggle=self.toggle_easy_mode)
        self.sidebar.pack(side='left', fill='y', padx=(0, 12))

        # Workspace Content
        self.workspace = ttk.Frame(middle)
        self.workspace.pack(side='left', fill='both', expand=True)

        # Bottom Status Bar
        foot = tk.Frame(self, bg='#e9dfeb', padx=15, pady=8)
        foot.pack(fill='x', side='bottom', before=middle)
        self.status_label = tk.Label(foot, textvariable=self.status_var, bg='#e9dfeb', fg='#60485e',
               font=('Segoe UI',9),anchor='w',justify='left')
        self.status_label.pack(side='left',fill='x',expand=True)
        self.footer_action=ttk.Button(foot,text='Review / Export safely →',style='Accent.TButton',command=lambda:self.switch_tab(TAB_REVIEW));self.footer_action.pack(side='right')

        self.switch_tab(TAB_DASHBOARD)

    def _bind_accessibility_shortcuts(self):
        """Global keyboard commands; shortcuts also appear in README v2.6."""
        self.bind_all('<Control-k>', lambda e: (self.open_screen_switcher(), 'break')[1])
        self.bind_all('<Control-f>', lambda e: (self.focus_current_search(), 'break')[1])
        self.bind_all('<Control-o>', lambda e: (self.open_file(), 'break')[1])
        self.bind_all('<Control-plus>', lambda e: (self.adjust_text_size(1), 'break')[1])
        self.bind_all('<Control-equal>', lambda e: (self.adjust_text_size(1), 'break')[1])
        self.bind_all('<Control-minus>', lambda e: (self.adjust_text_size(-1), 'break')[1])
        self.bind_all('<Control-0>', lambda e: (self.adjust_text_size(10 - self.ui_font_size), 'break')[1])
        self.bind_all('<F1>', lambda e: (self.show_keyboard_help(), 'break')[1])
        self.bind_all('<F6>', lambda e: (self.switch_tab(TAB_GEAR_LAB), 'break')[1])
        self.bind_all('<Control-r>', lambda e: (self.switch_tab(TAB_REVIEW), 'break')[1])

    def _popup_menu(self, menu, anchor):
        """Use native Tk menus for keyboard and screen-reader compatibility."""
        x=anchor.winfo_rootx()+max(0,anchor.winfo_width()-230)
        y=anchor.winfo_rooty()+anchor.winfo_height()+3
        try:menu.tk_popup(x,y)
        finally:menu.grab_release()

    def _remember_appearance(self):
        write_preferences({'font_size':self.ui_font_size,
                           'high_contrast':bool(self.high_contrast.get()),
                           'compact_tables':bool(self.compact_tables.get()),
                           'easy_mode':bool(self.easy_mode.get())})

    def toggle_easy_mode(self):
        """Hide experimental tooling in the navigation without disabling any save functionality."""
        self.sidebar.set_simple_mode(bool(self.easy_mode.get()))
        self._remember_appearance()
        self.status_var.set('Easy mode shows essential tools.' if self.easy_mode.get() else
                            'Advanced tools are visible. Experimental fields need extra care.')

    def show_getting_started(self):
        messagebox.showinfo('Save Studio — quick start',
            '1. CLOSE THE GAME and click Find my save.\n'
            '2. Use Quick Add to add organs, equipment or receipts; or use regular editing tools.\n'
            '3. Quick Add has its own Save New Copy button. Regular tools use Review & export.\n'
            '4. Export a separate copy before installing.\n\n'
            'SAFETY: Your game save is not changed while browsing or staging. '
            'Direct install creates a timestamped backup and validates the output.\n\n'
            'A 100% completion score is not verified: do not switch on all story flags.',
            parent=self)

    def _apply_initial_appearance(self):
        if self.ui_font_size!=10:
            old=self.ui_font_size
            self.ui_font_size=10
            self.adjust_text_size(old-10,save=False)
        if self.high_contrast.get():self.apply_table_contrast(save=False)
        self.apply_table_density(save=False)

    def _close_editor(self):
        if not self._confirm_quick_leave():return
        if self.changes or self.added_tags or self.gear_effect_plans:
            if not messagebox.askyesno('Discard staged edits?',
                   'Some changes have not been exported or installed. Close anyway?',parent=self):
                return
        self._remember_appearance()
        self.destroy()

    def apply_table_density(self,save=True):
        st=ttk.Style(self)
        compact=self.compact_tables.get()
        for name in ('Treeview','Reference.Treeview'):
            st.configure(name,rowheight=max(23,int(self.ui_font_size*(2.5 if compact else 3.2))))
        if save:self._remember_appearance()
        self.status_var.set('Compact table rows '+('enabled' if compact else 'disabled')+'.')

    def open_screen_switcher(self):
        """Ctrl+K provides quick keyboard navigation without mouse-scrolling the sidebar."""
        ScreenSwitcher(self, self.switch_tab, self.active_tab.get())

    def focus_current_search(self):
        """Ctrl+F focuses the search widget in whichever page is visible."""
        for child in self.workspace.winfo_children():
            if hasattr(child,'focus_search'):
                child.focus_search()
                return
            for attr in ('search_entry', 'entry'):
                field=getattr(child,attr,None)
                if field and field.winfo_exists():
                    field.focus_set();field.select_range(0,'end');return
            if hasattr(child,'notebook'):
                try:
                    p=child.notebook.nametowidget(child.notebook.select())
                    field=getattr(p,'entry',None)
                    if field and field.winfo_exists():
                        field.focus_set();field.select_range(0,'end');return
                except (tk.TclError,AttributeError):pass
        if hasattr(self,'search_entry') and self.search_entry.winfo_exists():
            self.search_entry.focus_set();self.search_entry.select_range(0,'end')

    def adjust_text_size(self, delta, save=True):
        """Scale table, default button and label fonts; reset with Ctrl+0."""
        self.ui_font_size = max(9, min(17, self.ui_font_size + delta))
        s = self.ui_font_size
        st = ttk.Style(self)
        for name in ('TLabel', 'Sub.TLabel', 'TButton', 'Nav.TButton'):
            st.configure(name, font=('Segoe UI', s))
        for name in ('Treeview', 'Reference.Treeview'):
            st.configure(name, font=('Segoe UI', s), rowheight=max(32, int(s * 3.2)))
        for name in ('Treeview.Heading', 'Reference.Treeview.Heading'):
            st.configure(name, font=('Segoe UI', s, 'bold'))
        st.configure('Section.TLabel', font=('Segoe UI', s + 4, 'bold'))
        st.configure('Accent.TButton', font=('Segoe UI', s, 'bold'))
        st.configure('Experiment.TButton', foreground='#12315a',background='#dfebfc',
                     font=('Segoe UI',10,'bold'),padding=(10,7))
        st.map('Experiment.TButton', background=[('active','#c4dafa')])
        st.configure('SafeCopy.TButton', foreground='#ffffff', background='#176f59', font=('Segoe UI', 11, 'bold'), padding=(15, 11))
        st.map('SafeCopy.TButton', background=[('active','#125a49')])
        st.configure('Danger.TButton', foreground='#7b2c2c', background='#ffeded', font=('Segoe UI',10), padding=(10,7))
        st.map('Danger.TButton', background=[('active','#ffdfdf')])
        st.configure('Success.TButton', font=('Segoe UI', s, 'bold'))
        st.configure('Quick.TButton', font=('Segoe UI', max(9,s-1), 'bold'))
        # Most table details are tk.Text (not ttk); resize them too.
        def walk(widget):
            for w in widget.winfo_children():
                if isinstance(w, tk.Text):
                    w.configure(font=('Segoe UI', s))
                walk(w)
        walk(self.workspace)
        self.apply_table_density(save=False)
        if save:self._remember_appearance()
        self.status_var.set(f'Table/text size: {s} pt  (Ctrl++ / Ctrl+- / Ctrl+0).')

    def apply_table_contrast(self, save=True):
        on = self.high_contrast.get()
        st = ttk.Style(self)
        bg, fg, head, selected = ('#000000','#ffffff','#262626','#ffda00') if on else ('#ffffff','#172033','#dae3ef','#a82b80')
        for name in ('Reference.Treeview', 'Treeview'):
            st.configure(name, background=bg, fieldbackground=bg, foreground=fg)
            st.map(name, foreground=[('selected', '#000000' if on else '#ffffff')],
                        background=[('selected', selected)])
        for name in ('Reference.Treeview.Heading','Treeview.Heading'):
            st.configure(name, background=head, foreground=fg if on else '#0f172a')
        # Alternate rows remain readable in both themes.
        def walk(widget):
            for w in widget.winfo_children():
                if isinstance(w, ttk.Treeview):
                    w.tag_configure('alternate', background='#222222' if on else '#f1f5f9', foreground=fg)
                    w.tag_configure('needs_review', background='#3f2600' if on else '#fff2cf',
                                    foreground='#fff3c3' if on else '#7a3800')
                walk(w)
        walk(self.workspace)
        if save:self._remember_appearance()
        self.status_var.set('High contrast TABLE mode ' + ('enabled' if on else 'disabled'))

    def show_keyboard_help(self):
        messagebox.showinfo('Keyboard & accessibility',
            'Ctrl+O: open a save\n'
            'Ctrl+F: focus search in current workspace\n'
            'Ctrl+K: quick switch between workspaces\n'
            'Ctrl++ / Ctrl+-: larger / smaller table text\n'
            'Ctrl+0: restore default text size\n'
            'Tab / Shift+Tab: move through controls\n'
            'Arrow keys: navigate table rows\n'
            'Click column headers: sort ascending / descending\n'
            'Ctrl+A: select visible table rows\n'
            'Ctrl+C: copy selected table rows\n'
            'Esc: clear explorer filters\n'
            'F6: open OT Equipment Studio\n'
            'Ctrl+R: review staged changes\n'
            'Delete (Equipment Studio): remove selected effect\n'
            'F1: show this help\n\n'
            'Use Menu > Appearance and help for contrast, sizing and table density.', parent=self)

    def _update_badges(self):
        total_edits = len(self.changes) + len(self.added_tags) + len(self.gear_effect_plans)
        if self.quick_page is not None and self.quick_page.pending:total_edits += len(self.quick_page.log)
        if self.file and self.parser:
            cls_short = self.header['class'].split('.')[-1] if self.header else ''
            self.file_banner_lbl.configure(
                text=f'{self.file.name}   •   {len(self.raw):,} bytes   •   {len(self.parser.editable_nodes()):,} editable fields   •   Source verified'
            )
        if total_edits > 0:
            self.pending_badge_lbl.configure(text=f'● {total_edits} Unsaved Change(s) Ready', fg='#b45309')
            self.sidebar.set_staged(total_edits)
        else:
            self.pending_badge_lbl.configure(text='✓ No Unsaved Changes', fg='#15803d')
            self.sidebar.set_staged(0)

    def _auto_detect_banner(self):
        if self.file:
            return
        found = find_saves()
        if found:
            self.status_var.set(f'Auto-detected {len(found)} save file(s) on your PC. Click "Find My Save" to open the newest one.')

    def alert(self, err):
        messagebox.showerror('Save Editor', str(err), parent=self)
        self.status_var.set(f'Error: {err}')

    # =========================================================================
    # FILE OPEN / FIND / LOAD
    # =========================================================================

    def find_file(self):
        found = find_saves()
        if not found:
            messagebox.showinfo('Find My Save', 'No automatic save path detected. Please select SlotData00.sav or SystemData.sav manually.', parent=self)
            return self.open_file()
        if len(found) == 1:
            return self.load(found[0])

        win = tk.Toplevel(self)
        win.title('Select Save File (Newest First)')
        win.geometry('840x340')
        win.transient(self)
        win.grab_set()
        ttk.Label(win, text='Detected Stupid Never Dies Save Files:', style='Section.TLabel').pack(anchor='w', padx=16, pady=(12, 6))
        lb = tk.Listbox(win, font=('Consolas', 10), height=10)
        lb.pack(fill='both', expand=True, padx=16, pady=4)
        for f in found:
            kind = '[CHARACTER SLOT]' if 'slotdata' in f.name.lower() else '[SYSTEM SETTINGS]'
            mtime = dt.datetime.fromtimestamp(f.stat().st_mtime).strftime('%Y-%m-%d %H:%M:%S')
            lb.insert('end', f'{mtime}  |  {kind:17s}  |  {f.stat().st_size:8,d} B  |  {f}')
        lb.selection_set(0)

        def pick():
            sel = lb.curselection()
            if sel:
                win.destroy()
                self.load(found[sel[0]])

        lb.bind('<Double-1>', lambda *_: pick())
        ttk.Button(win, text='Open Selected Save', style='Accent.TButton', command=pick).pack(pady=10)

    def _schedule_search_refresh(self, *_):
        """Wait for typing to settle; retain immediate refresh for actual edits."""
        if self._search_after is not None:
            self.after_cancel(self._search_after)
        self._search_after = self.after(160, self._run_search_refresh)

    def _run_search_refresh(self):
        self._search_after = None
        self._refresh_active_table()

    def open_file(self):
        local = os.environ.get('LOCALAPPDATA', '')
        init_dir = Path(local) / 'StupidNeverDies' / 'Saved' / 'SaveGames' if local else Path.cwd()
        if not init_dir.is_dir():
            init_dir = Path.cwd()
        name = filedialog.askopenfilename(
            title='Open SlotData00.sav or SystemData.sav',
            initialdir=str(init_dir),
            filetypes=[('Stupid Never Dies Save', '*.sav'), ('All Files', '*.*')],
            parent=self
        )
        if name:
            self.load(Path(name))

    def load(self, path: Path):
        if not self._confirm_quick_leave():return
        if (self.changes or self.added_tags or self.gear_effect_plans) and not messagebox.askyesno(
            'Discard Unsaved Changes?',
            'Loading another save file will discard your current unsaved changes. Continue?',
            parent=self
        ):
            return
        try:
            raw = path.read_bytes()
            wrapper, plain, header = unwrap(raw)
            parser = InnerParser(plain)
            self.quick_page = None
            self.file = path
            self.raw = raw
            self.wrapper = wrapper
            self.plain = plain
            self.header = header
            self.parser = parser
            self.source_hash = sha256_bytes(raw)
            self.changes.clear()
            self.added_tags.clear()
            self.gear_effect_plans.clear()
            self.gear_plan_permissions.clear()
            self.search_var.set('')
            self.subfilter_var.set('All')
            self._update_badges()
            self.status_var.set(f'Verified & decrypted {path.name} ({len(parser.nodes):,} total nodes, {len(parser.editable_nodes()):,} editable).')
            if 'RmoSystemSaveGame' in header['class']:
                self.switch_tab(TAB_SETTINGS)
            else:
                self.switch_tab(TAB_QUICK_ADD)
        except Exception as e:
            self.alert(e)

    # =========================================================================
    # TAB ROUTING
    # =========================================================================

    def _confirm_quick_leave(self):
        page = self.quick_page
        return not (page is not None and page.winfo_exists() and page.pending) or messagebox.askyesno('Discard workshop additions?', 'Quick Add has unsaved additions. Export your new copy first, or discard these additions and continue.',parent=self)

    def switch_tab(self, tab: str):
        if self.quick_page is not None and self.quick_page.winfo_exists():
            if tab == TAB_QUICK_ADD:return
            if not self._confirm_quick_leave():return
            self.quick_page = None
        if tab == TAB_QUICK_ADD and (self.changes or self.added_tags or self.gear_effect_plans):
            messagebox.showinfo('Regular changes pending','Export or discard regular staged changes before opening Quick Add.',parent=self);return
        if self.easy_mode.get() and tab not in self.sidebar.SIMPLE_TABS:
            self.easy_mode.set(False)
            self.sidebar.set_simple_mode(False)
            self._remember_appearance()
        if self._search_after is not None:
            self.after_cancel(self._search_after)
            self._search_after = None
        self.active_tab.set(tab)
        if tab==TAB_QUICK_ADD and self.parser is not None:self.footer_action.pack_forget()
        elif not self.footer_action.winfo_manager():self.footer_action.pack(side='right')
        self.sidebar.select(tab)
        for child in self.workspace.winfo_children():
            child.destroy()
        self.table_rows.clear()
        self.selected_node = None
        self.subfilter_var.set('All')
        self._update_badges()

        if self.parser is None:
            self._render_empty_state()
            return

        if tab == TAB_DASHBOARD:
            self._render_dashboard()
        elif tab == TAB_QUICK_ADD:
            if 'SlotSaveGame' in self.header['class']:
                self.quick_page = QuickAddPage(self,self.workspace);self.quick_page.pack(fill='both',expand=True)
            else:
                ttk.Label(self.workspace,text='Open SlotData00.sav to add items.',style='Section.TLabel').pack(pady=30)
        elif tab == TAB_REFERENCE:
            if 'SlotSaveGame' in self.header['class']:
                ReferenceExplorer(self, self.workspace).pack(fill='both', expand=True)
            else:
                ttk.Label(self.workspace, text='Reference Explorer requires SlotData00.sav, not SystemData.sav.',
                          style='Section.TLabel').pack(pady=30)
        elif tab == TAB_GEAR_MAX:
            if 'SlotSaveGame' in self.header['class']:
                GearMaxPage(self,self.workspace).pack(fill='both',expand=True)
            else:
                ttk.Label(self.workspace,text='Open SlotData00.sav to maximise equipment skills.',style='Section.TLabel').pack(pady=30)
        elif tab == TAB_GEAR_LAB:
            if "SlotSaveGame" in self.header["class"]:
                GearLabPage(self, self.workspace, initial_effect=self.pending_library_effect).pack(fill="both", expand=True)
                self.pending_library_effect = None
            else:
                ttk.Label(self.workspace, text="Equipment effects are stored in SlotData00.sav, not SystemData.sav.",style="Section.TLabel").pack(pady=30)
        elif tab == TAB_BULK:
            if 'SlotSaveGame' in self.header['class']:
                BulkWorkshop(self, self.workspace).pack(fill='both',expand=True)
            else:
                ttk.Label(self.workspace,text='Open SlotData00.sav to use the Bulk Workshop.',style='Section.TLabel').pack(pady=30)
        elif tab == TAB_ZOMBIE:
            if 'SlotSaveGame' in self.header['class']:
                ZombieReceiptsPage(self,self.workspace).pack(fill='both',expand=True)
            else:
                ttk.Label(self.workspace,text='Open SlotData00.sav for Zombie Skill receipts.',style='Section.TLabel').pack(pady=30)
        elif tab == TAB_EFFECTS:
            EffectsBrowser(self, self.workspace).pack(fill="both", expand=True)
        elif tab == TAB_ABILITIES:
            self._render_abilities()
        elif tab == TAB_REVIEW:
            self._render_review()
        elif tab == TAB_COMPLETION:
            if 'SlotSaveGame' in self.header['class']:
                CompletionAuditPage(self,self.workspace).pack(fill='both',expand=True)
            else:
                ttk.Label(self.workspace,text='Open SlotData00.sav to inspect completion records.',style='Section.TLabel').pack(pady=30)
        elif tab == TAB_RAW:
            FieldAtlas(self,self.workspace).pack(fill='both',expand=True)
        else:
            self._render_category_editor(tab)

    def _get_visual_icon(self, name, size=64):
        key=f'{name}_{size}'
        if key in self._ui_icons:return self._ui_icons[key]
        path=Path(__file__).parent/'data'/'ui'/'icons'/f'{name}{"_28" if size<64 else ""}.png'
        try:
            img=tk.PhotoImage(file=str(path))
        except (tk.TclError, OSError):return None
        self._ui_icons[key]=img
        return img

    def _render_empty_state(self):
        host=tk.Frame(self.workspace,bg='#ffffff',padx=20,pady=16,
                      highlightthickness=1,highlightbackground='#d9dfed')
        host.pack(fill='both',expand=True,pady=(4,9))
        top=tk.Frame(host,bg='#101929',padx=18,pady=12)
        top.pack(fill='x',pady=(0,16))
        art_path=Path(__file__).parent/'data'/'ui'/'hero_art.png'
        try:
            self.welcome_art=tk.PhotoImage(file=str(art_path))
            tk.Label(top,image=self.welcome_art,bg='#101929',bd=0).pack(side='right')
        except (tk.TclError,OSError):pass
        tk.Label(top,text='WELCOME TO SAVE STUDIO',bg='#101929',fg='#b6b1ff',
                 font=('Segoe UI',10,'bold')).pack(anchor='w',pady=(4,8))
        tk.Label(top,text='Your save. Your rules.',bg='#101929',fg='#ffffff',
                 font=('Segoe UI',22,'bold')).pack(anchor='w',pady=(0,6))
        tk.Label(top,text='Edit confidently. Export a verified copy first.',bg='#101929',fg='#cfcee9',
                 font=('Segoe UI',11),wraplength=460,justify='left').pack(anchor='w')
        steps=tk.Frame(host,bg='#ffffff');steps.pack(fill='x',pady=(0,14))
        step_data=[('01  OPEN','Choose your save','Use a copy or let Studio find your files.'),
                   ('02  EDIT','Pick a tool','Changes stay staged until you export.'),
                   ('03  EXPORT','Review a safe copy','Direct install needs extra confirmation.')]
        for j,(num,title,detail) in enumerate(step_data):
            steps.grid_columnconfigure(j,weight=1)
            item=tk.Frame(steps,bg='#f6f7fc',padx=14,pady=13,
                          highlightthickness=1,highlightbackground='#e4e6f4')
            item.grid(row=0,column=j,sticky='nsew',padx=(0,8) if j<2 else 0)
            tk.Label(item,text=num,bg='#f6f7fc',fg='#6553bd',font=('Segoe UI',10,'bold')).pack(anchor='w')
            tk.Label(item,text=title,bg='#f6f7fc',fg='#222a42',font=('Segoe UI',11,'bold')).pack(anchor='w',pady=(6,4))
            tk.Label(item,text=detail,bg='#f6f7fc',fg='#64748b',font=('Segoe UI',9),
                     wraplength=230,justify='left').pack(anchor='w')
        banner=tk.Frame(host,bg='#e9f6ec',padx=13,pady=9)
        banner.pack(fill='x',pady=(0,16))
        shield=self._get_visual_icon('shield',28)
        if shield:tk.Label(banner,image=shield,bg='#e9f6ec').pack(side='left',padx=(0,8))
        tk.Label(banner,text='SAVE-FIRST SAFETY  •  No changes to the game until you explicitly apply them.',
                 bg='#e9f6ec',fg='#21643d',font=('Segoe UI',10,'bold'),wraplength=850,justify='left').pack(side='left')
        buttons=tk.Frame(host,bg='#ffffff');buttons.pack(anchor='w',pady=(0,10))
        ttk.Button(buttons,text='Find my save',style='Accent.TButton',command=self.find_file).pack(side='left',padx=(0,10))
        ttk.Button(buttons,text='Browse for .sav',command=self.open_file).pack(side='left',padx=(0,10))
        ttk.Button(buttons,text='Start here / Help',command=self.show_getting_started).pack(side='left')
        tk.Label(host,text='Compatible with SlotData00.sav and SystemData.sav. 100% completion is not certified.',
                 bg='#ffffff',fg='#717d96',font=('Segoe UI',9),wraplength=900,justify='left').pack(anchor='w',pady=(8,0))

    # =========================================================================
    # 1. DASHBOARD TAB
    # =========================================================================

    def _render_dashboard(self):
        """Visual dashboard with vertical scrolling for small laptops and large-text modes."""
        pane=tk.Frame(self.workspace,bg='#f5f6fb')
        pane.pack(fill='both',expand=True)
        canvas=tk.Canvas(pane,bg='#f5f6fb',highlightthickness=0,bd=0)
        bar=ttk.Scrollbar(pane,orient='vertical',command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set)
        bar.pack(side='right',fill='y')
        canvas.pack(side='left',fill='both',expand=True)
        holder=tk.Frame(canvas,bg='#f5f6fb')
        window=canvas.create_window(0,0,window=holder,anchor='nw')
        def resize_content(_event):
            canvas.configure(scrollregion=canvas.bbox('all'))
        def resize_width(event):
            canvas.itemconfigure(window,width=event.width)
        holder.bind('<Configure>',resize_content)
        canvas.bind('<Configure>',resize_width)
        def wheel(event):
            if event.delta:canvas.yview_scroll(-int(event.delta/120) or -1,'units')
            return 'break'
        canvas.bind('<MouseWheel>',wheel)
        header=ttk.Frame(holder);header.pack(fill='x',pady=(0,10))
        ttk.Label(header,text='Save overview',style='Section.TLabel').pack(side='left')
        ttk.Button(header,text='Review & export a copy  →',style='Success.TButton',
                   command=lambda:self.switch_tab(TAB_REVIEW)).pack(side='right')
        flow=tk.Frame(holder,bg='#eef0fa',padx=13,pady=9)
        flow.pack(fill='x',pady=(0,10))
        tk.Label(flow,text='01   SAVE LOADED    →    02   CHOOSE CHANGES    →    03   REVIEW & EXPORT',
                 bg='#eef0fa',fg='#4f4aa0',font=('Segoe UI',10,'bold')).pack(side='left')
        ttk.Button(flow,text='Back up now',command=self.backup_now).pack(side='right')
        hero=tk.Frame(holder,bg='#101929',padx=15,pady=10);hero.pack(fill='x',pady=(0,12))
        try:
            if not getattr(self,'dashboard_art',None):
                self.dashboard_art=tk.PhotoImage(file=str(Path(__file__).parent/'data'/'ui'/'hero_art.png'))
            tk.Label(hero,image=self.dashboard_art,bg='#101929',bd=0).pack(side='right')
        except tk.TclError:pass
        tk.Label(hero,text='SAVE STUDIO  /  v3.6 BETA',bg='#101929',fg='#f8d8ef',font=('Segoe UI',18,'bold')).pack(anchor='w')
        tk.Label(hero,text='Browse, adjust, verify — export first, install only if needed.',bg='#101929',fg='#d5b8d4',font=('Segoe UI',10)).pack(anchor='w',pady=(4,0))
        is_slot='SlotSaveGame' in self.header['class']
        nodes=self.parser.editable_nodes()
        exp=self.parser.pathmap.get('Data.GameProgress.PlayerGrow.TotalExp')
        energy=scrap=None
        if is_slot:
            for n in nodes:
                if n.name!='value' or 'PlayerInventory' not in n.path:continue
                ctx=map_key_context(self.parser,n)
                if 'Inventory.Money.Energy' in ctx:energy=n
                if 'Inventory.Money.Scrap' in ctx:scrap=n
                if energy and scrap:break
        eq=self.parser.pathmap.get('Data.GameProgress.PlayerInventory.EquipmentItems')
        qty=eq.meta.get('count',0) if eq else 0
        def fmt(n):
            if n is None:return '—'
            x=self.changes.get(n.path,n.value)
            return f'{x:,}' if isinstance(x,int) else str(x)
        metrics=[('EQUIPMENT',str(qty)),('ENERGY',fmt(energy)),('SCRAP',fmt(scrap)),
                 ('PLAYER XP',fmt(exp)),('EDITABLE FIELDS',f'{len(nodes):,}'),
                 ('STAGED CHANGES',str(len(self.changes)+len(self.added_tags)+len(self.gear_effect_plans)))]
        board=tk.Frame(holder,bg='#f2edf3');board.pack(fill='x',pady=(0,12))
        for j in range(3):board.grid_columnconfigure(j,weight=1,uniform='metric')
        for i,(name,value) in enumerate(metrics):
            card=tk.Frame(board,bg='#ffffff',padx=13,pady=10,highlightthickness=1,highlightbackground='#dfd2e1')
            card.grid(row=i//3,column=i%3,sticky='nsew',padx=(0,8),pady=(0,7))
            tk.Label(card,text=name,bg='#ffffff',fg='#725d72',font=('Segoe UI',9,'bold')).pack(anchor='w')
            tk.Label(card,text=value,bg='#ffffff',fg='#a82b80',font=('Segoe UI',17,'bold')).pack(anchor='w',pady=(4,0))

        ttk.Label(holder,text='Where would you like to work?',style='Section.TLabel').pack(anchor='w',pady=(1,7))
        destinations=[
           ('Quick Add','Add organs, forge gear, unlock receipts',TAB_QUICK_ADD),
           ('Max equipment','Upgrade supported skills on owned gear',TAB_GEAR_MAX),
           ('Currency & organs','Edit owned resources and materials',TAB_WALLET),
           ('Skills & XP','Inspect progression and existing skills',TAB_SKILLS),
           ('Progression studio','Compare saves & import missing organs (beta)',TAB_COMPLETION),
           ('Bulk workshop','Apply changes to multiple owned items',TAB_BULK),
           ('Review changes','Export an edited copy safely',TAB_REVIEW),
        ]
        choices=tk.Frame(holder,bg='#f2edf3');choices.pack(fill='x',pady=(0,12))
        for j in range(2):choices.grid_columnconfigure(j,weight=1,uniform='routes')
        for i,(label,description,tab) in enumerate(destinations):
            panel=tk.Frame(choices,bg='#ffffff',padx=13,pady=9,highlightthickness=1,highlightbackground='#dfd2e1')
            panel.grid(row=i//2,column=i%2,sticky='nsew',padx=(0,8),pady=(0,7))
            icon_name={TAB_QUICK_ADD:'items',TAB_GEAR_MAX:'gear',TAB_WALLET:'wallet',TAB_SKILLS:'skills',
                       TAB_COMPLETION:'completion',TAB_BULK:'bulk',TAB_REVIEW:'review'}.get(tab,'file')
            glyph=self._get_visual_icon(icon_name,28)
            title_row=tk.Frame(panel,bg='#ffffff');title_row.pack(fill='x')
            if glyph:tk.Label(title_row,image=glyph,bg='#ffffff').pack(side='left',padx=(0,10))
            ttk.Button(title_row,text=label+'   →',command=lambda t=tab:self.switch_tab(t)).pack(side='left')
            tk.Label(panel,text=description,bg='#ffffff',fg='#64748b',font=('Segoe UI',9),anchor='w').pack(anchor='w',pady=(5,0))

        ttk.Label(holder,text='Offline changes only. Runtime mods do not belong in this editor.',style='Sub.TLabel',wraplength=850).pack(anchor='w',pady=(3,8))
        def bind_scroll(widget):
            if isinstance(widget,(tk.Frame,tk.Label,ttk.Label)):
                widget.bind('<MouseWheel>',wheel,add='+')
            for child in widget.winfo_children():bind_scroll(child)
        bind_scroll(holder)

    def _collect_tab_rows(self, tab: str) -> list[tuple]:
        # Original parser is immutable during staging; cache classification per tab.
        cache = self.parser.__dict__.setdefault('_snd_classified_rows', {})
        if tab in cache:
            return cache[tab]
        rows = []
        for n in self.parser.editable_nodes():
            if tab == TAB_INVENTORY and '.PlayerInventory.EquipmentItems[' in n.path and (n.name in ('DropLayer', 'StateFlags') or (n.name == 'EffectLevel' and isinstance(n.value, (int, float)) and n.value < 0)):
                continue  # internal locations/bitfields and non-levelled actions: Advanced only
            if field_status(n) in ('Locked metadata','Protected identifier','Structure / opaque','Fixed sentinel'):
                continue  # identities and save metadata belong in the Advanced screen only
            # Raw enum/string IDs in collections may identify assets, rather than editable quantities.
            # Keep them in the advanced explorer, not the everyday click-to-edit screens.
            if n.kind == 'str' and ('[' in n.path):
                continue
            ctx = map_key_context(self.parser, n)
            t_name, sub_group, friendly, desc = classify_node(self.parser, n, ctx)
            if t_name != tab:
                continue
            rows.append((n, sub_group, friendly, desc, ctx))
        cache[tab] = rows
        return rows

    def _render_category_editor(self, tab: str):
        all_rows = self._collect_tab_rows(tab)
        subgroups = ['All'] + list(dict.fromkeys(r[1] for r in all_rows))

        # Header & Search Bar
        hdr = ttk.Frame(self.workspace)
        hdr.pack(fill='x', pady=(0, 8))
        ttk.Label(hdr, text=tab.strip(), style='Section.TLabel').pack(side='left')
        ttk.Label(hdr, textvariable=self.row_count_var, style='Sub.TLabel').pack(side='right')
        if tab == TAB_INVENTORY:
            ttk.Button(hdr, text='Understand all gear effects', style='Accent.TButton', command=self.show_gear_guide).pack(side='right', padx=12)
            tk.Label(self.workspace, text='Equipment effects are shown by what they do. Saved Effect Level is an internal number — NOT a bonus percentage. Loot rarity and chest-spawn chances are not editable here.',
                     bg='#fff3d6', fg='#6b3f00', font=('Segoe UI', 9, 'bold'), anchor='w', padx=12, pady=7, wraplength=1120).pack(fill='x', pady=(0, 7))

        filter_bar = tk.Frame(self.workspace, bg='#ffffff', padx=12, pady=8, highlightthickness=1, highlightbackground='#cbd5e1')
        filter_bar.pack(fill='x', pady=(0, 8))
        tk.Label(filter_bar, text='Search:', bg='#ffffff', font=('Segoe UI', 10, 'bold')).pack(side='left', padx=(0, 6))
        self.search_entry = ttk.Entry(filter_bar, textvariable=self.search_var, width=32)
        self.search_entry.pack(side='left', padx=(0, 14))

        tk.Label(filter_bar, text='Filter Group:', bg='#ffffff', font=('Segoe UI', 10, 'bold')).pack(side='left', padx=(0, 6))
        cb = ttk.Combobox(filter_bar, textvariable=self.subfilter_var, values=subgroups, state='readonly', width=28)
        cb.pack(side='left', padx=(0, 12))
        cb.bind('<<ComboboxSelected>>', lambda *_: self._refresh_active_table())

        ttk.Button(filter_bar, text='Clear Search', command=lambda: (self.search_var.set(''), self.subfilter_var.set('All'), self._refresh_active_table())).pack(side='left')

        # Main Treeview Table
        tbl_wrap = ttk.Frame(self.workspace)
        tbl_wrap.pack(fill='both', expand=True)

        self.table = ttk.Treeview(
            tbl_wrap,
            columns=('group', 'name', 'current', 'staged', 'id'),
            show='headings',
            selectmode='browse'
        )
        for col, title, width in [
            ('group', 'Sub-Category', 190),
            ('name', 'Item / Property Name', 340),
            ('current', 'Saved Value', 130),
            ('staged', 'Staged New Value', 140),
            ('id', 'Internal Game Tag / Path', 290),
        ]:
            self.table.heading(col, text=title)
            self.table.column(col, width=width, minwidth=90)

        self.table.configure(displaycolumns=('group', 'name', 'current', 'staged'))  # keep technical ID searchable, not visible
        self.table.tag_configure('changed', background='#fef3c7')
        sc = ttk.Scrollbar(tbl_wrap, orient='vertical', command=self.table.yview)
        self.table.configure(yscrollcommand=sc.set)
        sc.pack(side='right', fill='y')
        self.table.pack(side='left', fill='both', expand=True)
        self.table.bind('<<TreeviewSelect>>', self._on_row_select)

        # Bottom Inspector & Quick-Edit Panel
        ed = tk.Frame(self.workspace, bg='#ffffff', padx=16, pady=12, highlightthickness=1, highlightbackground='#cbd5e1')
        ed.pack(fill='x', pady=(10, 0))

        tk.Label(ed, textvariable=self.selected_title_var, bg='#ffffff', fg='#0f172a', font=('Segoe UI', 11, 'bold')).pack(anchor='w')
        tk.Label(ed, textvariable=self.selected_desc_var, bg='#475569', fg='#ffffff', padx=10, pady=7, font=('Segoe UI', 10), wraplength=1120, justify='left', anchor='w').pack(fill='x', pady=(4, 10))

        ctrl = tk.Frame(ed, bg='#ffffff')
        ctrl.pack(fill='x')
        tk.Label(ctrl, text='New value:', bg='#ffffff', font=('Segoe UI', 10, 'bold')).pack(side='left', padx=(0, 8))
        self.val_entry = ttk.Entry(ctrl, textvariable=self.amount_var, width=22)
        self.val_entry.pack(side='left', padx=(0, 8))
        self.val_entry.bind('<Return>', lambda *_: self._stage_selected())
        ttk.Button(ctrl, text='Add change (Enter)', style='Accent.TButton', command=self._stage_selected).pack(side='left', padx=(0, 6))
        ttk.Button(ctrl, text='Undo this change', command=self._undo_selected).pack(side='left', padx=(0, 12))

        quick = tk.Frame(ed, bg='#ffffff')
        quick.pack(fill='x', pady=(8, 0))
        tk.Label(quick, text='Numbers:', bg='#ffffff', fg='#64748b', font=('Segoe UI', 9, 'bold')).pack(side='left', padx=(0, 8))
        for lbl, fn in [
            ('+100', lambda: self._quick_adjust(100, relative=True)),
            ('+1,000', lambda: self._quick_adjust(1000, relative=True)),
            ('+10,000', lambda: self._quick_adjust(10000, relative=True)),
            ('Set 99', lambda: self._quick_adjust(99, relative=False)),
            ('Set 999', lambda: self._quick_adjust(999, relative=False)),
            ('Set 99,999', lambda: self._quick_adjust(99999, relative=False)),
        ]:
            ttk.Button(quick, text=lbl, style='Quick.TButton', command=fn).pack(side='left', padx=3)

        self._refresh_active_table()

    def show_gear_guide(self):
        """Read-only equipment guide derived from CURRENT save, not guessed bonuses."""
        if not self.parser or not self.header or 'SlotSaveGame' not in self.header.get('class', ''):
            return self.alert('Open your character SlotData00.sav to see equipment effects.')
        owned = self.parser.pathmap.get('Data.GameProgress.PlayerInventory.EquipmentItems')
        count = owned.meta.get('count', 0) if owned else 0
        items = [equipment_info(self.parser, i) for i in range(count)]
        pop = tk.Toplevel(self)
        pop.title('Your equipment — what each skill does')
        pop.geometry('1110x690')
        pop.minsize(850, 540)
        pop.transient(self)
        head = tk.Frame(pop, bg='#0f172a', padx=18, pady=12)
        head.pack(fill='x')
        tk.Label(head, text='Your equipment & skill effects', bg='#0f172a', fg='white', font=('Segoe UI', 17, 'bold')).pack(anchor='w')
        tk.Label(head, text='Read-only guide · based on the equipment saved in your character slot', bg='#0f172a', fg='#cbd5e1', font=('Segoe UI', 10)).pack(anchor='w')
        msg=tk.Label(pop, text='The save identifies effect TYPES and CONDITIONS. It does not reveal the bonus formula. Increasing Effect Level may not increase the displayed bonus.',
                     bg='#fff3d6', fg='#633d00', font=('Segoe UI', 10, 'bold'), wraplength=1010, padx=14, pady=9, justify='left')
        msg.pack(fill='x')
        frame=ttk.Frame(pop, padding=12)  # packed last, after details reserve their height
        tree=ttk.Treeview(frame,columns=('equipped','gear','rarity','pwr','effect'),show='headings',height=12,selectmode='browse')
        for col, label, width in [('equipped','Using?',80),('gear','Gear piece',210),('rarity','Rarity',140),('pwr','PWR',70),('effect','Recorded skill(s)',470)]:
            tree.heading(col,text=label);tree.column(col,width=width,anchor='w')
        scrollbar=ttk.Scrollbar(frame,orient='vertical',command=tree.yview);tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right',fill='y');tree.pack(side='left',fill='both',expand=True)
        for item in items:
            effect_names=', '.join(e['name'] for e in item['effects']) or 'No effect recorded'
            tree.insert('','end',iid=str(item['index']),values=('Yes' if item['equipped'] else 'No',item['name']+' — '+item['slot'],item['rarity_label'],item['power'],effect_names))
        bottom=tk.Frame(pop,bg='#f1f5f9',padx=15,pady=12);bottom.pack(side='bottom',fill='x')
        detail=tk.Text(bottom,height=8,wrap='word',font=('Segoe UI',10),bg='#ffffff',fg='#1f2937',relief='flat',padx=12,pady=8)
        detail.pack(fill='x')
        def choose(_=None):
            selection=tree.selection()
            if not selection: return
            item=items[int(selection[0])]
            parts=[f"{item['name']} ({item['slot']})  |  {item['rarity_label']}  |  Power {item['power']}  |  {'Equipped' if item['equipped'] else 'Not equipped'}",'']
            for e in item['effects']:
                parts.append(f"PASSIVE/ACTION {e['index']+1}: {e['name']}  [{e['group']}]")
                parts.append(f"What it does: {e['description']}")
                parts.append(f"When it works: {e['trigger']} — {e['trigger_description']}")
                parts.append(f"Saved effect level: {e['level']} (NOT a percentage)")
                parts.append(f"Unknown / warning: {e['caveat']}")
                parts.append('')
            if not item['effects']: parts.append('No effect was found in this save for the item.')
            detail.configure(state='normal');detail.delete('1.0','end');detail.insert('1.0','\n'.join(parts));detail.configure(state='disabled')
        tree.bind('<<TreeviewSelect>>',choose)
        if items:
            preferred=next((str(i['index']) for i in items if i['equipped']), '0')
            tree.selection_set(preferred);tree.see(preferred);choose()
        tk.Label(pop,text='This guide does not edit your save. For changes, return to Items & Gear and use Review & Save.',
                 fg='#475569',bg='#f1f5f9',font=('Segoe UI',9),padx=12,pady=7).pack(side='bottom',fill='x')
        frame.pack(fill='both',expand=True)

    def _refresh_active_table(self):
        tab = self.active_tab.get()
        if tab == TAB_RAW:
            return  # Field Atlas owns its paginated search and staging
        if not hasattr(self, 'table') or not self.table.winfo_exists() or not self.parser:
            return

        q = self.search_var.get().strip().lower()
        sub = self.subfilter_var.get()
        prev_sel = self.table.selection()
        prev_path = self.table_rows[prev_sel[0]][0].path if (prev_sel and prev_sel[0] in self.table_rows) else None
        yview = self.table.yview()

        self.table.delete(*self.table.get_children())
        self.table_rows.clear()

        rows = self._collect_tab_rows(tab)
        restore_iid = None
        for idx, row in enumerate(rows):
            n, sub_group, friendly, desc, ctx = row
            if sub != 'All' and sub_group != sub:
                continue
            ident = extract_last_tag(ctx) or n.path
            haystack = f'{sub_group} {friendly} {desc} {ident} {n.path} {n.value}'.lower()
            if q and q not in haystack:
                continue

            iid = str(idx)
            changed = n.path in self.changes
            cur_str = 'Yes' if n.value is True else ('No' if n.value is False else str(n.value))
            staged_val = self.changes.get(n.path)
            staged_str = ('Yes' if staged_val is True else ('No' if staged_val is False else str(staged_val))) if changed else '—'

            self.table.insert(
                '', 'end', iid=iid,
                values=(sub_group, friendly, cur_str, staged_str, ident),
                tags=('changed',) if changed else ()
            )
            self.table_rows[iid] = row
            if prev_path and n.path == prev_path:
                restore_iid = iid

        if restore_iid:
            self.table.selection_set(restore_iid)
            self.table.focus(restore_iid)
        elif self.table.get_children():
            first = self.table.get_children()[0]
            self.table.selection_set(first)
            self._on_row_select()
        if yview:
            self.table.yview_moveto(yview[0])

        self.row_count_var.set(f'Showing {len(self.table_rows)} field(s)  •  {len(self.changes) + len(self.added_tags)} total staged edit(s)')

    def _on_row_select(self, *_):
        sel = self.table.selection()
        if not sel or sel[0] not in self.table_rows:
            return
        n, sub_group, friendly, desc, ctx = self.table_rows[sel[0]]
        self.selected_node = n
        self.selected_label = friendly
        self.selected_title_var.set(friendly if self.active_tab.get() != TAB_RAW else f'{friendly} [{n.type}]')
        self.selected_desc_var.set(desc if self.active_tab.get() != TAB_RAW else f'{desc}   |   Path: {n.path}')
        cur = self.changes.get(n.path, n.value)
        self.amount_var.set(str(cur) if cur is not None else '')

    def _stage_selected(self):
        n = self.selected_node
        if not n:
            return self.alert('Select a row in the table first.')
        if not n.editable:
            return self.alert('This field is structural/read-only.')
        if is_protected_identifier(n) and not self.allow_protected_var.get():
            return self.alert('Identifier/Tag fields are protected by default. Enable "Allow Protected ID Edits" in Raw Explorer only if you want to replace an existing ID.')

        if n.kind == 'str' and '[' in n.path and not self.allow_protected_var.get():
            return self.alert('This text identifies a game object. Change it only from Advanced view after enabling ID editing.')

        raw_str = self.amount_var.get().strip()
        try:
            val = validate_edit(n, raw_str, self.allow_protected_var.get())
            if n.path.startswith('Data.GameOption.SoundManagerConfig.'):
                require(isinstance(val, (int, float)) and 0 <= val <= 1,
                        'Audio volume must be between 0 and 1 (for example, 0.5 is 50%).')
            if val == n.value:
                self.changes.pop(n.path, None)
            else:
                self.changes[n.path] = val
            self._update_badges()
            self.status_var.set(f'Staged: {self.selected_label} ({n.value} → {val})')
            self._refresh_active_table()
        except Exception as e:
            self.alert(e)

    def _undo_selected(self):
        if self.selected_node:
            self.changes.pop(self.selected_node.path, None)
            self._update_badges()
            self.status_var.set(f'Reverted staged change for {self.selected_label}.')
            self._refresh_active_table()

    def _quick_adjust(self, amount: int, relative: bool):
        n = self.selected_node
        if not n or n.kind not in ('b', 'B', 'h', 'H', 'i', 'I', 'q', 'Q', 'f', 'd'):
            return self.alert('Select a numeric field first to use Quick Set buttons.')
        base = self.changes.get(n.path, n.value or 0)
        new_val = (base + amount) if relative else amount
        self.amount_var.set(str(new_val))
        self._stage_selected()

    # =========================================================================
    # 3. ABILITIES & UNLOCKS TAB
    # =========================================================================

    def _render_abilities(self):
        if 'RmoSlotSaveGame' not in self.header['class']:
            ttk.Label(self.workspace, text='Abilities are stored in your character save.', style='Section.TLabel').pack(anchor='w', pady=12)
            ttk.Label(self.workspace, text='Open SlotData00.sav to view ability records. This file only stores system settings.', style='Sub.TLabel').pack(anchor='w', pady=8)
            return
        ttk.Label(self.workspace, text='Action Unlocks & Recorded Progression Sets', style='Section.TLabel').pack(anchor='w', pady=(0, 6))
        ttk.Label(
            self.workspace,
            text='These are saved action records, not guaranteed working abilities. Add only missing records; test in-game with a backup.',
            style='Sub.TLabel'
        ).pack(anchor='w', pady=(0, 12))

        unlocks = existing_unlocks(self.parser) if 'SlotSaveGame' in self.header['class'] else []
        cards_frame = ttk.Frame(self.workspace)
        cards_frame.pack(fill='x', pady=(0, 14))

        self.unlock_vars: dict[str, tk.BooleanVar] = {}
        for tag in KNOWN_UNLOCK_TAGS:
            title, desc = ACTION_TAG_INFO.get(tag, (tag, ''))
            present = tag in unlocks
            row = tk.Frame(cards_frame, bg='#ffffff', padx=14, pady=10, highlightthickness=1, highlightbackground='#cbd5e1')
            row.pack(fill='x', pady=3)
            left = tk.Frame(row, bg='#ffffff')
            left.pack(side='left', fill='x', expand=True)
            tk.Label(left, text=f'{title}   ({tag})', bg='#ffffff', fg='#0f172a', font=('Segoe UI', 10, 'bold')).pack(anchor='w')
            tk.Label(left, text=desc, bg='#ffffff', fg='#64748b', font=('Segoe UI', 9)).pack(anchor='w')

            if present:
                tk.Label(row, text='✓ RECORD PRESENT IN SAVE', bg='#dcfce7', fg='#166534', padx=10, pady=4, font=('Segoe UI', 9, 'bold')).pack(side='right')
            else:
                v = tk.BooleanVar(value=(tag in self.added_tags))
                self.unlock_vars[tag] = v
                ttk.Checkbutton(
                    row, text='Add record (experimental)', variable=v,
                    command=self._sync_unlock_checkboxes
                ).pack(side='right', padx=8)

        # Read-only summary of recorded sets (Davy Tasks, WishList, Encyclopedia, Tips)
        ttk.Label(self.workspace, text='Recorded Unlock Sets in This Save (Read-Only Summary)', style='Section.TLabel').pack(anchor='w', pady=(10, 6))
        sets_box = tk.Frame(self.workspace, bg='#ffffff', padx=14, pady=10, highlightthickness=1, highlightbackground='#cbd5e1')
        sets_box.pack(fill='both', expand=True)

        tree = ttk.Treeview(sets_box, columns=('collection', 'count', 'sample'), show='headings', height=8)
        tree.heading('collection', text='Progression Collection')
        tree.heading('count', text='Recorded Entries')
        tree.heading('sample', text='Sample Unlocked Tags / IDs')
        tree.column('collection', width=280)
        tree.column('count', width=130)
        tree.column('sample', width=650)
        tree.pack(fill='both', expand=True)

        collection_paths = [
            ('Action flags recorded in save', 'Data.GameProgress.StoryProgress.OverwriteUnlockFlags'),
            ('First Appeared Enemies', 'Data.GameProgress.EnemyFirstAppearFinishedFlags'),
            ('Completed Davy Tasks', 'Data.GameProgress.DavyTaskProgress.CompletedDavyTaskSet'),
            ('Unlocked WishList Tasks', 'Data.GameProgress.WishListProgress.ReleaseWishListSet'),
            ('Unlocked Encyclopedia Tabs', 'Data.GameProgress.EncyclopediaProgress.NewEncyclopediaTabIdList'),
            ('Unlocked Tutorial Tips', 'Data.GameProgress.TipsProgress.OpenTipsIDList'),
        ]
        for label, cpath in collection_paths:
            cnode = self.parser.pathmap.get(cpath)
            if not cnode:
                continue
            cnt = cnode.meta.get('count', 0)
            samples = [
                str(q.value) for q in self.parser.nodes
                if q.path.startswith(cpath + '[') and q.kind == 'str' and q.value
            ]
            tree.insert('', 'end', values=(label, str(cnt), ', '.join(samples[:6]) + (' ...' if len(samples) > 6 else '')))

    def _sync_unlock_checkboxes(self):
        self.added_tags = [t for t, v in self.unlock_vars.items() if v.get()]
        self._update_badges()
        self.status_var.set(f'{len(self.added_tags)} new action unlock tag(s) staged for insertion.')

    # =========================================================================
    # 4. RAW FIELD EXPLORER (ALL 1,965 FIELDS + SAVE DIFF + JSON/GVAS EXPORT)
    # =========================================================================

    # =========================================================================
    # 5. REVIEW & SAVE TAB (WITH INDIVIDUAL ROW REMOVAL)
    # =========================================================================

    def _render_review(self):
        ttk.Label(self.workspace, text='Review changes before saving', style='Section.TLabel').pack(anchor='w', pady=(0, 6))
        ttk.Label(
            self.workspace,
            text='Safest option: export a separate verified copy first. Installing over a live save requires a verified backup and typed confirmation.',
            style='Sub.TLabel'
        ).pack(anchor='w', pady=(0, 10))

        wrap_tbl = ttk.Frame(self.workspace)
        wrap_tbl.pack(fill='both', expand=True)

        self.rev_tree = ttk.Treeview(wrap_tbl, columns=('section', 'name', 'before', 'after', 'path'), show='headings')
        for col, title, w in [
            ('section', 'Category', 170),
            ('name', 'Item / Property', 280),
            ('before', 'Saved Value', 140),
            ('after', 'New Value', 140),
            ('path', 'Technical Path / Tag', 360),
        ]:
            self.rev_tree.heading(col, text=title)
            self.rev_tree.column(col, width=w)
        sc = ttk.Scrollbar(wrap_tbl, orient='vertical', command=self.rev_tree.yview)
        self.rev_tree.configure(yscrollcommand=sc.set)
        sc.pack(side='right', fill='y')
        self.rev_tree.pack(side='left', fill='both', expand=True)

        self.rev_map: dict[str, tuple[str, str]] = {}
        idx = 0
        for path, new_val in self.changes.items():
            n = self.parser.pathmap.get(path)
            if not n:
                continue
            ctx = map_key_context(self.parser, n)
            t_name, sub_group, friendly, _ = classify_node(self.parser, n, ctx)
            iid = f'chg_{idx}'
            idx += 1
            self.rev_tree.insert('', 'end', iid=iid, values=(t_name.strip(), friendly, str(n.value), str(new_val), path))
            self.rev_map[iid] = ('change', path)

        for gear_ix, new_specs in sorted(self.gear_effect_plans.items()):
            old_specs = get_effect_specs(self.parser, gear_ix)
            info = equipment_info(self.parser, gear_ix)
            for slot_ix, new_spec in enumerate(new_specs):
                old_spec = old_specs[slot_ix] if slot_ix < len(old_specs) else None
                before = (f'{effect_info(old_spec.identifier)[0]} · level {old_spec.level}' if old_spec else '(new slot)')
                after = f'{effect_info(new_spec.identifier)[0]} · level {new_spec.level}'
                iid=f'gear_{idx}';idx+=1
                self.rev_tree.insert('', 'end', iid=iid, values=('Gear Effects Lab', f'{info["slot"]} {info["code"]} · Effect {slot_ix+1}',before,after,f'EquipmentItems[{gear_ix}].EffectSlots[{slot_ix}]'))
                self.rev_map[iid]=('gear',gear_ix)
            # If a gear's staged plan has fewer slots, display removed ones separately.
            for slot_ix in range(len(new_specs),len(old_specs)):
                old_spec=old_specs[slot_ix]
                iid=f'gear_{idx}';idx+=1
                self.rev_tree.insert('', 'end',iid=iid,values=('Gear Effects Lab',f'{info["slot"]} {info["code"]} · Effect {slot_ix+1}',f'{effect_info(old_spec.identifier)[0]} · level {old_spec.level}','(removed)',f'EquipmentItems[{gear_ix}].EffectSlots[{slot_ix}]'))
                self.rev_map[iid]=('gear',gear_ix)

        for tag in self.added_tags:
            title, _ = ACTION_TAG_INFO.get(tag, ('', ''))
            iid = f'tag_{idx}'
            idx += 1
            self.rev_tree.insert('', 'end', iid=iid, values=('🔓 Abilities', f'Insert Unlock: {title}', 'Not recorded', 'Add experimental record', tag))
            self.rev_map[iid] = ('tag', tag)

        btn_bar = tk.Frame(self.workspace, bg='#ffffff', padx=16, pady=14, highlightthickness=1, highlightbackground='#cbd5e1')
        btn_bar.pack(fill='x', pady=(12, 0))

        ttk.Button(btn_bar, text='Export Verified Copy (.sav) — Recommended', style='SafeCopy.TButton', command=self.save_copy).pack(side='left', padx=(0, 8))
        ttk.Button(btn_bar, text='Remove selected edit', command=self._remove_selected_review_item).pack(side='left', padx=(0, 8))
        ttk.Button(btn_bar, text='Install to Game (backup + confirmation)', style='Danger.TButton', command=self.install).pack(side='right', padx=(6, 0))
        ttk.Button(btn_bar, text='Discard all', command=self.clear_changes).pack(side='right')

    def _remove_selected_review_item(self):
        sel = self.rev_tree.selection()
        if not sel:
            return self.alert('Select a change row in the review table to remove it.')
        kind, key = self.rev_map[sel[0]]
        if kind == 'change':
            self.changes.pop(key, None)
        elif kind == 'tag' and key in self.added_tags:
            self.added_tags.remove(key)
        elif kind == 'gear':
            if not messagebox.askyesno('Undo all changes to this item', 'Remove the staged effect edits for the entire selected gear piece?', parent=self): return
            self.gear_effect_plans.pop(key,None)
            self.gear_plan_permissions.pop(key,None)
        self._update_badges()
        self.switch_tab(TAB_REVIEW)

    def clear_changes(self):
        if not self.changes and not self.added_tags and not self.gear_effect_plans:
            return
        if messagebox.askyesno('Discard All Staged Changes', 'Remove all staged edits from memory?', parent=self):
            self.changes.clear()
            self.added_tags.clear()
            self.gear_effect_plans.clear()
            self.gear_plan_permissions.clear()
            self._update_badges()
            self.switch_tab(TAB_REVIEW)

    # =========================================================================
    # CRYPTOGRAPHIC BUILD, BACKUP, INSTALL, RESTORE, DIFF & EXPORT
    # =========================================================================

    def _build_validated_save(self) -> bytes:
        require(self.file is not None and self.parser is not None, 'Open a save file first.')
        require(bool(self.changes or self.added_tags or self.gear_effect_plans), 'No staged changes to save.')
        for p,v in self.changes.items():
            validate_edit(self.parser.pathmap[p],v,self.allow_protected_var.get())
        protected = [p for p in self.changes if is_protected_identifier(self.parser.pathmap[p]) or (self.parser.pathmap[p].kind == 'str' and '[' in p)]
        require(not protected or self.allow_protected_var.get(), 'Protected ID/Tag edits require enabling "Allow Protected ID/Tag Edits" in Raw Explorer.')

        # Never let the technical editor and the Gear Lab patch the same serialized slot array.
        for path in self.changes:
            match=re.match(r'Data\.GameProgress\.PlayerInventory\.EquipmentItems\[(\d+)\]\.EffectSlots(?:\[|$)',path)
            if match and int(match.group(1)) in self.gear_effect_plans:
                raise SaveError('An ordinary edit and Gear Lab both change the same item effect. Undo one of them first.')
        edited = apply_changes(self.plain, self.parser, self.changes) if self.changes else self.plain
        if self.gear_effect_plans:
            edited = apply_effect_plans(edited, InnerParser(edited), self.gear_effect_plans,
                                        self.gear_plan_permissions)
        if self.added_tags:
            edited = append_known_unlocks(edited, InnerParser(edited), self.added_tags)
        encrypted = wrap(self.wrapper, edited)
        _, verify_plain, _ = unwrap(encrypted)
        require(verify_plain == edited, 'Post-encryption round-trip check failed.')
        reparse = InnerParser(verify_plain)
        for path, val in self.changes.items():
            node = reparse.pathmap.get(path)
            require(node is not None, f'Edited field missing after reparse: {path}')
            if node.kind in ('f', 'd'):
                require(abs(node.value - float(val)) <= max(1e-5, abs(float(val)) * 1e-6), f'Float verification failed on {path}')
            else:
                require(node.value == val, f'Value verification failed on {path}')
        for idx, specs in self.gear_effect_plans.items():
            require(get_effect_specs(reparse,idx)==specs, f'Gear effect changes missing from item {idx+1}')
        for tag in self.added_tags:
            require(tag in existing_unlocks(reparse), f'Inserted tag missing after round-trip: {tag}')
        return encrypted

    def _create_backup(self) -> Path:
        bdir = self.file.parent / 'SND_Save_Editor_Backups'
        bdir.mkdir(exist_ok=True)
        stamp = dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        target = bdir / f'{self.file.stem}_{stamp}.sav'
        shutil.copy2(self.file, target)
        require(target.read_bytes() == self.file.read_bytes(), 'Backup byte verification failed.')
        self.status_var.set(f'Backup created: {target}')
        return target

    def backup_now(self):
        if not self.file:
            return self.alert('Open a save file first.')
        try:
            require(self.file.exists(), 'Loaded save file no longer exists on disk.')
            require(not is_game_running(), 'Close Stupid Never Dies before creating a live backup.')
            b = self._create_backup()
            messagebox.showinfo('Backup Complete', f'Verified backup saved to:\n{b}', parent=self)
        except Exception as e:
            self.alert(e)

    def install(self):
        try:
            output = self._build_validated_save()
            require(not is_game_running(), 'Close Stupid Never Dies completely before installing edited saves.')
            require(
                self.file.exists() and sha256_bytes(self.file.read_bytes()) == self.source_hash,
                'The save file on disk changed since you opened it. Reload the save first.'
            )
        except Exception as e:
            return self.alert(e)

        if not messagebox.askyesno(
            'Apply & Install Edited Save',
            f'Install {len(self.changes)} value edit(s), {len(self.gear_effect_plans)} gear-effect rebuild(s), and {len(self.added_tags)} unlock insertion(s) to:\n{self.file}\n\n'
            'A timestamped backup of your original save will be created automatically in SND_Save_Editor_Backups.\n\nProceed?',
            parent=self
        ):
            return

        typed = simpledialog.askstring(
            'Confirm original save replacement',
            'Your original save will be backed up and REPLACED.\n'
            'Type APPLY (uppercase) to continue.\n\n'
            'Tip: Export Verified Copy is the safer option.',
            parent=self
        )
        if typed != 'APPLY':
            return
        tmp = None
        try:
            require(not is_game_running(), 'Game process is running.')
            backup_path = self._create_backup()
            with tempfile.NamedTemporaryFile(dir=self.file.parent, delete=False, prefix='.snd_inst_', suffix='.tmp') as f:
                tmp = Path(f.name)
                f.write(output)
                f.flush()
                os.fsync(f.fileno())
            require(unwrap(tmp.read_bytes())[1] == unwrap(output)[1], 'Temporary file verification failed.')
            require(not is_game_running(), 'Game launched during install; aborting.')
            os.replace(tmp, self.file)
            tmp = None
            require(self.file.read_bytes() == output, 'Final written save verification failed.')

            self.changes.clear()
            self.added_tags.clear()
            self.gear_effect_plans.clear()
            self.gear_plan_permissions.clear()
            self.raw = output
            self.source_hash = sha256_bytes(output)
            self.wrapper, self.plain, self.header = unwrap(output)
            self.parser = InnerParser(self.plain)
            self._update_badges()
            self.switch_tab(TAB_DASHBOARD)
            messagebox.showinfo(
                'Save Installed Successfully',
                f'Your changes have been encrypted, verified, and installed to:\n{self.file}\n\n'
                f'Automatic Backup:\n{backup_path}',
                parent=self
            )
        except Exception as e:
            self.alert(e)
        finally:
            if tmp and tmp.exists():
                tmp.unlink()

    def save_copy(self):
        try:
            output = self._build_validated_save()
            assert_source_unchanged(self.file,self.source_hash)
        except Exception as e:
            return self.alert(e)

        dest = filedialog.asksaveasfilename(
            title='Export VERIFIED COPY — your game save is not replaced',
            initialdir=str(self.file.parent),
            initialfile=f'{self.file.stem}_EDITED_COPY.sav',
            defaultextension='.sav',
            filetypes=[('Stupid Never Dies save', '*.sav')],
            parent=self
        )
        if not dest:return
        try:
            path=Path(dest)
            require(path.resolve()!=self.file.resolve(), 'Never export over the active save. Choose a different name.')
            require(path.suffix.lower()=='.sav', 'Output must end with .sav')
            assert_source_unchanged(self.file,self.source_hash)
            write_verified_new_copy(path,output)
            self.status_var.set(f'Encrypted, validated copy saved to {path}')
            messagebox.showinfo('Verified Copy Created',
                f'Created a separate encrypted save copy:\n{path}\n\n'
                'Your original game save has NOT changed.\n'
                'To test it in-game, close the game and use Apply to Game with automatic backup.',parent=self)
        except Exception as e:self.alert(e)

    def restore_backup(self):
        if self.quick_page is not None and self.quick_page.pending:
            return self.alert('Export or reset workshop additions before restoring a backup.')
        if not self.file:
            return self.alert('Open the target save file first so the editor knows which slot to restore.')
        try:
            require(not is_game_running(), 'Close Stupid Never Dies before restoring a backup.')
            bdir = self.file.parent / 'SND_Save_Editor_Backups'
            require(bdir.is_dir(), f'No backup folder found at:\n{bdir}')
        except Exception as e:
            return self.alert(e)

        chosen = filedialog.askopenfilename(
            title='Select Backup File to Restore',
            initialdir=str(bdir),
            filetypes=[('Save Backups', '*.sav')],
            parent=self
        )
        if not chosen:
            return
        bpath = Path(chosen)
        try:
            require(bpath.parent.resolve() == bdir.resolve() and bpath.name.startswith(self.file.stem + '_'),
                    'This backup does not belong to the selected game save file.')
            raw_bak = bpath.read_bytes()
            _, _, backup_header = unwrap(raw_bak)
            require(backup_header['class'] == self.header['class'], 'Wrong save type. Cannot restore a settings save over a character save.')
            if not messagebox.askyesno('Restore Backup', f'Restore backup:\n{bpath.name}\n\nover:\n{self.file.name}?', parent=self):
                return
            require(not is_game_running(), 'The game started. Close it before restoring.')
            recovery = self._create_backup()
            tmp_restore = None
            try:
                with tempfile.NamedTemporaryFile(dir=self.file.parent, delete=False, prefix='.snd_restore_', suffix='.tmp') as f:
                    tmp_restore = Path(f.name)
                    f.write(raw_bak)
                    f.flush()
                    os.fsync(f.fileno())
                require(tmp_restore.read_bytes() == raw_bak, 'Restore copy was not written correctly.')
                require(not is_game_running(), 'The game started. Close it before restoring.')
                os.replace(tmp_restore, self.file)
                tmp_restore = None
            finally:
                if tmp_restore and tmp_restore.exists():
                    tmp_restore.unlink()
            self.changes.clear()
            self.added_tags.clear()
            self.load(self.file)
            messagebox.showinfo('Backup Restored', f'Restored {bpath.name}.\n\nPrevious state backed up at:\n{recovery}', parent=self)
        except Exception as e:
            self.alert(e)

    def compare_saves(self):
        if not self.parser:
            return
        other_file = filedialog.askopenfilename(
            title='Select Second Save File to Compare Against',
            initialdir=str(self.file.parent),
            filetypes=[('Game Saves', '*.sav')],
            parent=self
        )
        if not other_file:
            return
        try:
            other_path = Path(other_file)
            _, other_plain, other_header = unwrap(other_path.read_bytes())
            require(other_header['class'] == self.header['class'], 'Choose a save of the same type (character vs settings).')
            other_parser = InnerParser(other_plain)
            diffs = []
            all_paths = sorted(set(self.parser.pathmap) | set(other_parser.pathmap))
            for p in all_paths:
                a = self.parser.pathmap.get(p)
                b = other_parser.pathmap.get(p)
                if a and b and not a.editable and not b.editable:
                    continue
                va = a.value if a else '(missing)'
                vb = b.value if b else '(missing)'
                if va != vb:
                    ctx = map_key_context(self.parser, a) if a else map_key_context(other_parser, b)
                    diffs.append((p, str(va), str(vb), ctx))

            win = tk.Toplevel(self)
            win.title(f'Field comparison (index-based): {self.file.name} vs {other_path.name} ({len(diffs)} differences)')
            win.geometry('1120x660')
            win.transient(self)
            t = ttk.Treeview(win, columns=('path', 'curr', 'other', 'ctx'), show='headings')
            for col, title, w in [
                ('path', 'Field Path', 450),
                ('curr', f'Current ({self.file.name})', 180),
                ('other', f'Compared ({other_path.name})', 180),
                ('ctx', 'Context / Tag', 260),
            ]:
                t.heading(col, text=title)
                t.column(col, width=w)
            sc = ttk.Scrollbar(win, orient='vertical', command=t.yview)
            t.configure(yscrollcommand=sc.set)
            sc.pack(side='right', fill='y', padx=(0, 12), pady=12)
            t.pack(side='left', fill='both', expand=True, padx=(12, 0), pady=12)
            for d in diffs:
                t.insert('', 'end', values=d)
        except Exception as e:
            self.alert(e)

    def export_report(self):
        if not self.file or not self.parser:
            return
        dest = filedialog.asksaveasfilename(
            title='Export Parsed Field Report (.json)',
            initialdir=str(self.file.parent),
            initialfile=f'{self.file.stem}.fields.json',
            defaultextension='.json',
            filetypes=[('JSON', '*.json')],
            parent=self
        )
        if dest:
            try:
                obj = report_for_save(self.file, self.wrapper, self.plain, self.header, self.parser)
                obj['staged_changes'] = self.changes
                obj['staged_unlock_insertions'] = self.added_tags
                Path(dest).write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding='utf-8')
                self.status_var.set(f'Exported JSON report to {dest}')
            except Exception as e:
                self.alert(e)

    def export_gvas(self):
        if not self.file or not self.plain:
            return
        dest = filedialog.asksaveasfilename(
            title='Export Decrypted Inner GVAS Archive (.gvas)',
            initialdir=str(self.file.parent),
            initialfile=f'{self.file.stem}.decrypted.gvas',
            defaultextension='.gvas',
            filetypes=[('Decrypted GVAS', '*.gvas')],
            parent=self
        )
        if dest:
            try:
                Path(dest).write_bytes(self.plain)
                self.status_var.set(f'Exported decrypted inner GVAS to {dest}')
            except Exception as e:
                self.alert(e)


if __name__ == '__main__':
    CompleteSaveEditor().mainloop()

