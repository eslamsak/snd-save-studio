"""Verify optional launch/build documentation remains present and conservative."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class TestLaunchers(unittest.TestCase):
    def test_windows_launcher_and_build_scripts_present(self):
        for name in ('START_EDITOR.cmd', 'RUN_EDITOR.cmd', 'SETUP_WINDOWS.cmd',
                     'BUILD_WINDOWS_PORTABLE.cmd', 'BUILD_WINDOWS_ONE_EXE.cmd',
                     'launch_snd.py', 'requirements-build.txt'):
            with self.subTest(name=name):
                self.assertTrue((ROOT / name).is_file())

    def test_launchers_do_not_modify_game_saves_directly(self):
        for name in ('START_EDITOR.cmd','RUN_EDITOR.cmd','SETUP_WINDOWS.cmd'):
            content = (ROOT / name).read_text(encoding='utf-8').lower()
            self.assertNotIn('slotdata00.sav', content)
            self.assertNotIn('systemdata.sav', content)
            self.assertNotIn('powershell -enc', content)

    def test_beta_caveat_documented(self):
        contents = (ROOT/'docs/RELEASE_STATUS.md').read_text(encoding='utf-8').lower()
        self.assertIn('not finished', contents)
        self.assertIn('not verified', contents)

if __name__ == '__main__':
    unittest.main()
