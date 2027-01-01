import unittest
from pathlib import Path

class ReadmeTests(unittest.TestCase):
    def test_readme_has_usage_and_safety_boundary(self):
        text = Path('README.md').read_text(encoding='utf-8')
        for token in ('python3 -m lineage_beauty', '不刷机', '不修改系统分区', 'manifest.sha256', '标准库'):
            self.assertIn(token, text)

if __name__ == '__main__': unittest.main()
