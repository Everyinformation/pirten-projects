import unittest
from pathlib import Path

class DesignDocumentTests(unittest.TestCase):
    def test_design_declares_scope_and_acceptance(self):
        text = Path('DESIGN.md').read_text(encoding='utf-8')
        for token in ('确定性 ZIP', '输入', '不包含系统镜像', '验收标准'):
            self.assertIn(token, text)

if __name__ == '__main__':
    unittest.main()
