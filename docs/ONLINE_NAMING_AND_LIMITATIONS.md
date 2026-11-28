# Stupid Never Dies v2.4 — naming audit and reliable limits

**Research date:** 29 October 2026.

## Confirmed game concepts from published sources

- [Official SEGA English page](https://stupidneverdies.sega.com/asia-en/) calls the equipment system **Body Hack**/**Overtech** and distinguishes **Active** and **Passive Skills**.
- [Game guide](https://www.stupidneverdies-game.wiki/builds/stupid-never-dies-where-to-install-ot-gear) calls Acelino's shop **Ink on the Brain**, describes **OT Parts** as crafting resources, and separates installed gear from inventory parts.
- [Gear guide](https://www.stupidneverdies.space/en/guide/stupid-never-dies-gear-guide) distinguishes Passive, Auto and Active effects. This does *not* verify a machine-readable ID list.
- [Skills guide](https://www.stupidneverdies.site/wiki/skills) distinguishes temporary randomized **Style skills**, Bessie Burger's **Zombie Skills**, and gear-based skills. Its authors do not claim a full published canonical skill database.
- [RPG Site review](https://www.rpgsite.net/review/21590-stupid-never-dies-review) describes four gear positions, with one associated with a separate action ability.
- [Indie Games Devel review](https://indiegamesdevel.com/stupid-never-dies-review-eleven-styles-ten-minutes-and-a-girl-to-save/) reports rarities from 1 to 5 stars and observed gear passive lines, but not the engine's capacity for fabricated effect arrays.

## Names directly observed in save, vs. display improvements

| Internal data | UI name | Basis / confidence |
|---|---|---|
| `Inventory.Money.Organs.*` | `<monster> organ` | Verified owned inventory currency-tag path; descriptive layout |
| `Gaikotsu` | Skeleton (Gaikotsu) | Humanized monster name; preserves literal Japanese identifier |
| `Willowisp` | Will-o'-the-Wisp | Humanized widely-used monster name; preserves original searchable tag |
| `Inventory.Money.Energy` | OT Energy | Confirmed genre/game term, token plus external game guides |
| `Inventory.Money.Scrap` | Scrap | Literal source name |
| `Player.Equipment.*` | Head / left arm / right arm / legs | Observed gear positions and online coverage |
| `Leg.Data13` | Amethyst O-0008 | Only for this specific code, corroborated by previous user's visible game screenshot / v2.3 report |
| `1083_DropRateAdditive_Z` | Item drop rate | Original v2.3 screenshot association; actual formula unknown |
| `EffectLevel=100` | Internal level 100 | Actual scalar from file; NOT verified 100% bonus |
| `None` trigger on `0001_SwordAction` etc. | Active OT skill | Save identifier + game system categories; native action retained at original level |
| `LevelUpReceipt.Receipt.*` | Zombie receipt / skill record | Verified set of 52 receipt identifiers; does NOT mean all equipped or available in current run |
| `CoreSkillGrowData` | Core / Style progression | Verified progression records; not the associated randomized Style skills |

**Important:** `DataNN` equipment variants stay labeled by internal code unless an exact name mapping has been verified. Other web guides did **not** publish authoritative pairings. Fabricating names would make item editing dangerous.

## Save-specific findings

- `SlotData00(20261029-144931).sav` decrypted with the existing v2.3 code and had **132 gear pieces**: 78 Common, 30 Uncommon, 24 Rare (none Epic/Legendary).
- 4 equipped: gear indices zero-based `6, 22, 32, 38` (head, legs, right arm, left arm).
- 29 distinct observed effect ID + trigger combinations, **5 unique constant-passive IDs**, 5 unique active identifiers and 19 conditional/auto combinations.
- 16 owned monster organ stacks; OT Energy and Scrap are separate money-like entries.
- Equipped left-arm Reflective Beam Barrier (#38) has no native active record in its current three drop-rate slots, but another owned copy of that exact equipment tag has `0011_ReflectiveBeamBarrier` with level -1. The Bulk Workshop recovers only verified same-gear actions and **does not** assign a different weapon's active action.
- The default 4-equipped edit serializes 37 effect slots: `[9,9,9,10]`, with the active barrier action still present in the left-arm record.

## No unsupported gameplay claims

- Five identical drop-rate effects on a gear piece are a data-level experiment. The game's stacking, caps and UI slot limits have **not** been verified.
- The saved number `100` does not itself imply +100% drop chance; previous game screenshot reportedly showed +30 after a level-100 edit.
- Item **quantity**, item **rarity**, monster **rarity**, spawned **elite count**, chest spawn **rate**, and Stupid Parry **core exposure chance** are distinct systems. The latter spawn/rate mechanics are not identified as editable fields in this save.
- Never use historical `LimitTime` or saved `Duration` ranks as a confirmed 30-minute game timer override without a controlled in-game diff.

**Method:** actual parsed structures take precedence over unofficial naming lists. The public sources establish concepts, not an exhaustive reliable numeric stat formula or skill ID database.
