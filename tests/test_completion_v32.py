import unittest
from types import SimpleNamespace
from save_editor.core.completion_audit import inspect_progress, PROGRESSION_GROUPS

def node(path,value,editable=True):
    return SimpleNamespace(path=path,value=value,editable=editable)

class CompletionAuditTests(unittest.TestCase):
    def test_only_progress_counts_no_values_or_ids(self):
        nodes=[node('Data.GameProgress.StoryProgress.IsClear',True),
               node('Data.GameProgress.StoryProgress.IsLocked',False),
               node('Data.GameProgress.StoryProgress.Score',9),
               node('Data.GameProgress.StoryProgress.Preview',None,False),
               node('SteamID','private-id'),
               node('Data.GameProgress.EncyclopediaProgress.Count',0)]
        report=inspect_progress(nodes)
        story=report['sections']['StoryProgress']
        self.assertEqual(story['fields'],4)
        self.assertEqual(story['true_flags'],1)
        self.assertEqual(story['false_flags'],1)
        self.assertEqual(story['numeric_nonzero'],1)
        self.assertEqual(story['collections'],1)
        self.assertEqual(report['sections']['EncyclopediaProgress']['numeric_zero'],1)
        self.assertFalse(report['completion_verified'])
        self.assertNotIn('private-id',str(report))
        self.assertNotIn('percentage',report)
        self.assertEqual(len(report['sections']),len(PROGRESSION_GROUPS))

if __name__=='__main__':unittest.main()
