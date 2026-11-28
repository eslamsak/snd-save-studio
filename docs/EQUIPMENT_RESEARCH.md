# Stupid Never Dies — equipment, effects and dungeon timer

**Reviewed 26 October 2026.** Separates **observed save structures**, **visible in-game results**, and **third-party game reporting**. The official developer does not publish a complete numerical effect or stacking formula.

## Evidence from the five saves

- Newest `SlotData00(5).sav` has **44 owned pieces**, **67 total equipment-effect slot records**, **1,435 editable values** and **3,460 parsed nodes**. The file encrypts/decrypts correctly.
- The saved effects include **13 distinct effect IDs** and **17 combinations of effect ID + activation condition**.
- Four equipped items now each retain three identical `1083_DropRateAdditive_Z` passive entries, 12 total. User screenshots showed the 12 lines as `Item Drop Rate +30`, but statistical stacking is **not tested**.
- New effect: `0810_AttackUp_always` occurs with **low-health** and **daytime-stage** triggers, showing why the effect ID alone is not enough to explain when it works.
- The newest save has 44 equipment entries spanning Common, Uncommon and Rare; there are no naturally obtained Epic/Legendary examples in this snapshot. The editor must not invent effects for other rarities.
- `EffectLevel` is the saved internal level. Changing it to 100 does not establish a 100% benefit. The user showed an item displaying +30 at level 100.

## What is documented externally

- Official SEGA/GPTRACK50 site: **Body Hack gear** grants Active and Passive Skills; the character has distinct head and arm/leg components; Acelino develops and installs OT gear at Ink on the Brain. https://stupidneverdies.sega.com/en-uk/
- Into Indie Games beginner guide (19 October): OT gear can have background passive effects and condition-triggered Auto Skills. Higher-rarity equipment **may** have multiple passives. Equipment presets can be switched at Landing Areas. https://intoindiegames.com/walkthrough-hub/stupid-never-dies-6-beginner-tips-tricks/
- Indie Games Devel review (20 October): four equipment positions; rarity influences power and lines of bonuses (reviewer's playthrough) but this is **not** a verified engine cap. That review reports Mino's yellow Ice Cream timer extension from about +30 to +45 seconds. https://indiegamesdevel.com/stupid-never-dies-review-eleven-styles-ten-minutes-and-a-girl-to-save/
- RPG Site review (release week): the dungeon time limit is approximately 12 minutes at the starting state; time extensions exist but are limited. Three of the four OT equipment slots focus mainly on passive bonuses while another provides an additional active action. https://www.rpgsite.net/review/21590-stupid-never-dies-review
- Other accessible recent guides mention timer pickups, layer Time Boosts and pausing the countdown at Landing Areas: https://www.stupidneverdies-game.wiki/guides/stupid-never-dies-how-to-extend-the-time-limit

## Known limits versus unknowns

| Issue | Status |
|---|---|
| Four equipment positions (head, arms, legs) | Documented and confirmed in user's screenshots |
| Saved effect entries can be cloned to three slots | Validated in edited save and visibly displayed in the game |
| Higher rarities naturally carry additional bonuses | Supported by reviews and existing rare saved items; exact tier caps unproven |
| Twelve +30 lines give +360 actual item drop chance | **Unknown**; neither independent chance nor stacking formula verified |
| Item Drop Rate increases rare-item rarity | **Not proven**; quantity/drop rate and rarity-selection are different systems |
| Level 100 sets +100% drop rate | **False as a demonstrated interpretation**; it remained +30 on the user's equipment screen |
| OT Energy / Materials change future loot chance | **Not established**; changing inventory counts only changes holdings |
| Editor can increase dungeon countdown to 30 minutes | **Not established** |
| Previous-run `LimitTime` changes future dungeon countdown | **Not established**; likely a historical-result field |
| `Player.Growth.Present.Duration` controls timer | **Not verified** and should not be edited as timer |

## How to identify the genuine timer upgrade

1. While the game is closed, back up `SlotData00.sav` and `SystemData.sav` before buying the **Mino's Ice Cream -> Yellow -> Dungeon Timer Extension** upgrade.
2. Start the game and buy exactly **one timer upgrade**, with no other upgrades or equipment changes.
3. Save, close the game, and copy the same two `.sav` files as "after".
4. Compare before/after decrypted node paths to identify a plausible permanent rank. Only then investigate a timer control (and test actual next-run time).

Do not edit previous-run timer statistics to try to obtain more time.
