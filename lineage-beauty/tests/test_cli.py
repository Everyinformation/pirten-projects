import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

class CLITests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, '-m', 'lineage_beauty', *args], text=True, capture_output=True)

    def test_init_validate_generate_pack(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / 'theme.json'
            out = Path(tmp) / 'out'
            package = Path(tmp) / 'theme.zip'
            result = self.run_cli('init', str(config))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(self.run_cli('validate', str(config)).returncode, 0)
            self.assertEqual(self.run_cli('generate', str(config), str(out)).returncode, 0)
            self.assertTrue((out / 'module.prop').exists())
            self.assertEqual(self.run_cli('pack', str(config), str(package)).returncode, 0)
            self.assertTrue(package.exists())

    def test_invalid_config_exit_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'bad.json'
            path.write_text('{bad')
            result = self.run_cli('validate', str(path))
            self.assertEqual(result.returncode, 2)
            self.assertIn('error:', result.stderr)

if __name__ == '__main__': unittest.main()
