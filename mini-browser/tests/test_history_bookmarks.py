import tempfile, time, unittest
from pathlib import Path
from minibrowser.history import HistoryStore
from minibrowser.bookmarks import BookmarkTree, import_netscape

class HistoryBookmarkTests(unittest.TestCase):
    def test_history_counts_search_prune(self):
        h = HistoryStore(); h.add_visit("https://example.com", "Example", when=1); h.add_visit("https://example.com", "Example", when=2)
        self.assertEqual(h.visit_count("https://example.com"), 2); self.assertEqual(len(h.search("Example")), 1); self.assertEqual(h.prune(max_rows=1), 1); h.close()

    def test_bookmark_formats_escape_and_folders(self):
        tree = BookmarkTree(); folder = tree.add_folder("News & Stuff"); tree.add_bookmark('<tag>', 'https://e.test/?a="x"', folder)
        exported = tree.export_netscape(); self.assertIn("News &amp; Stuff", exported); self.assertIn("&quot;", exported)
        imported = import_netscape(exported); self.assertEqual(imported.find_url('https://e.test/?a="x"')[0].title, '<tag>')
        restored = BookmarkTree.from_json(tree.to_json()); self.assertEqual(len(restored.find_url('https://e.test/?a="x"')), 1)

if __name__ == "__main__": unittest.main()
