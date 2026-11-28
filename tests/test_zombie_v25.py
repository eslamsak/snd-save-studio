"""Run: py -3 TEST_ZOMBIE_RECEIPTS_v2.5.py "path/to/SlotData00.sav"
No source file edits. Tests structure and AEAD-like integrity wrapper round-trip.
"""
import sys
from pathlib import Path
from save_editor.core.snd_core import unwrap,wrap,InnerParser,SaveError
from save_editor.core.zombie_receipts_core import purchased_receipts,summary,experimental_filter_purchased

def test(file):
    original=file.read_bytes()
    w,plain,h=unwrap(original)
    parser=InnerParser(plain)
    s=summary(parser)
    print('Input:',file.name,'Receipts:',s['purchased_count'],'Rarity distribution:',s['tiers'])
    for mode in ['global_highest','per_skill_highest']:
        edited,report=experimental_filter_purchased(plain,parser,mode)
        encrypted=wrap(w,edited)
        assert unwrap(encrypted)[1]==edited
        assert len(purchased_receipts(InnerParser(edited)))==report['after']
        print(f"PASS {mode}: purchased entries {report['before']} -> {report['after']}; separate-copy encode/decode OK")
    try:
        result,report=experimental_filter_purchased(plain,parser,'legendary_only')
        print('Legendary test possible:',report['after'])
    except SaveError as exc:
        print('EXPECTED Legendary refusal:',exc)
    assert file.read_bytes()==original,'Read-only input changed!'
    print('PASS source unmodified')

if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('Usage: python TEST_ZOMBIE_RECEIPTS_v2.5.py "SlotData00.sav"')
    test(Path(sys.argv[1]))
