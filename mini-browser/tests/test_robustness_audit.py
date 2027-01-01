import json, tempfile, unittest
from pathlib import Path
from minibrowser.urltools import URLSecurityError, normalize_input
from minibrowser.history import HistoryStore
from minibrowser.bookmarks import BookmarkTree
from minibrowser.downloads import DownloadManager
from minibrowser.session import load_session

class RobustnessAuditTests(unittest.TestCase):
    def test_unicode_and_huge_input(self):
        with self.assertRaises((URLSecurityError, ValueError)): normalize_input('x' * 20000)
        with self.assertRaises((URLSecurityError, ValueError)): normalize_input('http://[not-ipv6')
        self.assertTrue(normalize_input('https://例え.テスト').value.startswith('https://xn--'))
    def test_corrupt_sqlite_and_json(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'history.sqlite'; db.write_bytes(b'not sqlite'); h=HistoryStore(db); self.assertEqual(h.search(),[]); h.close()
            p=Path(d)/'bookmarks.json'; p.write_text('[' + '"x",'*1000 + ']'); self.assertEqual(len(BookmarkTree.from_json(p.read_text()).root.children),0)
            s=Path(d)/'session.json'; s.write_text('{"tabs": ['); self.assertEqual(len(load_session(s).tabs),1)
    def test_empty_download_state(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'state.json'; p.write_text('[{"url":"x","path":"y","received":"bad"}]'); self.assertEqual(DownloadManager(d,p).load(),[])
if __name__=='__main__': unittest.main()
