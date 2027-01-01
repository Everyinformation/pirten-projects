import tempfile, unittest
from pathlib import Path
from minibrowser.urltools import URLSecurityError, normalize_input
from minibrowser.bookmarks import BookmarkTree
from minibrowser.downloads import DownloadManager, collision_free_path

class SecurityAuditTests(unittest.TestCase):
    def test_url_bypass_variants(self):
        for value in (' JAVASCRIPT:alert(1)', 'data:text/html,<script>x</script>', 'vbscript:foo', 'http://user:pass@example.com', 'file://remote/share'):
            with self.assertRaises((URLSecurityError, ValueError)): normalize_input(value)
    def test_download_paths_confined(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(collision_free_path(d, '/etc/passwd').parent.resolve(), Path(d).resolve())
            manager=DownloadManager(d); task=manager.new_task('https://e/x','safe'); task.path=str(Path(d).parent/'escape'); manager.start(task,lambda u,o:[b'x']); self.assertEqual(task.status,'failed')
    def test_html_export_escapes_script_payload(self):
        tree=BookmarkTree(); tree.add_bookmark('<script>alert(1)</script>', 'https://e/?q=" onmouseover="bad')
        output=tree.export_netscape(); self.assertNotIn('<script>', output); self.assertNotIn('onmouseover="bad', output); self.assertIn('&lt;script&gt;', output)
    def test_sql_queries_are_value_based(self):
        from minibrowser.history import HistoryStore
        h=HistoryStore(); h.add_visit("https://example/?q=' OR 1=1 --"); self.assertEqual(len(h.search("' OR 1=1 --")),1); h.close()

if __name__=='__main__': unittest.main()
