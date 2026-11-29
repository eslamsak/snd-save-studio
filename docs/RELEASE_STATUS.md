# v3.6 Loot Workshop — experimental beta

**Not finished; not fully tested.** Windows builds, independent security checks and in-game acceptance are not verified.

## New in v3.6
- Quick Add opens automatically for slot saves. Three simple tabs, readable dropdowns, one cumulative in-memory workshop and a persistent Save New Copy button.
- Add 100 of every known missing organ or a selected organ with a chosen quantity. Existing amounts are untouched; known IDs are not a complete game catalogue.
- Add known purchased receipt records individually or in bulk. Recipe availability is not established by the saved field alone.
- Forge new gear from observed complete collected templates with eight known fields and no preset links. Retain recorded model, rarity, power, layer, state flags; clone only known serialized effect slots. Four distinct effects: four passives or three passives plus one compatible auto/native active. Fixed negative effect levels remain unchanged. Four slots and new combinations are experimental.
- Original comic-style icons, rarity-coloured equipment cards, shorter display names and compact laptop layout. Prior editing and comparison workspaces remain available.
- Receipt validation uses indexed path lookup; tag template validation is performed once per bulk append. Avoid repeat parsing after identical encrypted write verification (retained from v3.5).

## Verified locally
- 22 automated source tests passed. No personal saves included in the test suite.
- Community earlier save: 13 missing organ IDs, 17 additional known purchased receipts, three equipment records (four passives, three passives + auto, three passives + native active). All old scalar values and original input bytes preserved; output re-encrypted, re-opened and verified.
- Larger private 1.1 MB slot: 29 missing organs, 87 missing purchased receipts and all three four-effect presets verified in the same manner. Counts reflect the known catalogue plus optional reference, not total game content.
- Bulk organs + receipts including load/parse: about 0.64 s on the community earlier slot; 2.03 s on the larger slot in one local run. Not a platform-independent performance claim.
- GUI exercised on Linux Tk at 1020x700 and 1180x780; buttons and effect dropdowns visible. Native Windows layout is still pending.

## NOT verified
- Actual game acceptance of new gear, four-skill stacking, receipt availability, all organs, full story completion or achievements.
- Native Windows executable, antivirus scan, patch compatibility, cloud save behaviour and complete catalogues.
- Rights to redistribute game-derived encryption/reference data. No unrestricted redistribution licence asserted.

Back up before testing. Report reproducible errors without uploading personal saves.
