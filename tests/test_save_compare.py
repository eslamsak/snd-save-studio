import unittest
from types import SimpleNamespace
from save_editor.core.snd_core import Node, SaveError
from save_editor.core.save_compare import compare

def parser(items, header='Slot'):
    base='Data.GameProgress.StoryProgress.FlagCounts'
    nodes=[Node(base,'FlagCounts','MapProperty',0,0,0,meta={'count':len(items)})]
    for i,(k,v) in enumerate(items):
        nodes.extend([Node(f'{base}[{i}].key','key','NameProperty',0,0,0,value=k,kind='str'),Node(f'{base}[{i}].value','value','IntProperty',0,0,0,value=v,kind='i',editable=True)])
    nodes.append(Node('SteamID','SteamID','UInt64Property',0,0,0,value=123456789,kind='Q'))
    return SimpleNamespace(header={'class':header},nodes=nodes,pathmap={n.path:n for n in nodes})

class TestComparison(unittest.TestCase):
    def test_map_reorder_is_not_change(self):
        r=compare(parser([('one',1),('two',2)]),parser([('two',2),('one',1)]))
        self.assertEqual(r['collections'][1]['changes'],[])
        self.assertNotIn('123456789',str(r))
    def test_key_changes(self):
        r=compare(parser([('one',1),('two',2)]),parser([('two',3),('three',1)]))
        self.assertEqual({x['status'] for x in r['collections'][1]['changes']},{'added','changed','removed'})
    def test_class_mismatch(self):
        with self.assertRaises(SaveError):compare(parser([]),parser([],header='System'))
