import subprocess, sys, tempfile, unittest
class CLITests(unittest.TestCase):
    def run_cli(self,*args): return subprocess.run([sys.executable,'-m','minibrowser',*args],capture_output=True,text=True)
    def test_help_version_open(self):
        self.assertEqual(self.run_cli('--version').returncode,0); self.assertIn('1.0.0',self.run_cli('--version').stdout); self.assertIn('usage:',self.run_cli('--help').stdout); self.assertIn('https://example.com/',self.run_cli('--open','example.com').stdout)
    def test_reject_open(self): self.assertNotEqual(self.run_cli('--open','javascript:bad').returncode,0)
    def test_bookmark_export_import(self):
        with tempfile.TemporaryDirectory() as d:
            out=f'{d}/bookmarks.json'; exported=f'{d}/out.html'; self.assertEqual(self.run_cli('--export-bookmarks',exported,'--bookmarks',out).returncode,0); self.assertTrue(__import__('pathlib').Path(exported).exists()); self.assertEqual(self.run_cli('--import-bookmarks',exported,'--bookmarks',out).returncode,0)
if __name__=='__main__': unittest.main()
