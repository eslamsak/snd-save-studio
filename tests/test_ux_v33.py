import unittest
from save_editor.ui.preferences import DEFAULTS
from save_editor.ui.workspace_shell import NavigationSidebar, NAV_GROUPS
from save_editor.app import VERSION, TAB_COMPLETION, TAB_REVIEW

class NewUserExperienceTests(unittest.TestCase):
    def test_user_friendly_defaults(self):
        self.assertTrue(DEFAULTS['easy_mode'])
        self.assertIn('Home', NavigationSidebar.SIMPLE_TABS)
        self.assertIn('Review & Save', NavigationSidebar.SIMPLE_TABS)
        self.assertIn('Completion Audit', NavigationSidebar.SIMPLE_TABS)
        self.assertNotIn('Abilities (experimental flags)', NavigationSidebar.SIMPLE_TABS)
    def test_all_simple_screens_are_real(self):
        all_screen_names={t for _,tabs in NAV_GROUPS for t in tabs}
        self.assertFalse(NavigationSidebar.SIMPLE_TABS-all_screen_names)
        self.assertEqual(VERSION,'3.4.0')
        self.assertIn(TAB_REVIEW,all_screen_names)
        self.assertIn(TAB_COMPLETION,all_screen_names)
if __name__=='__main__':unittest.main()
