import tempfile, unittest
from pathlib import Path
from minibrowser.settings import SettingsStore
from minibrowser.search import search_url, SearchEngine

class SettingsSearchTests(unittest.TestCase):
    def test_defaults_validation_migration(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "settings.json"; p.write_text('{"version":1,"start_page":"https://example.com"}')
            s = SettingsStore(p); self.assertEqual(s.get("homepage"), "https://example.com"); s.set("javascript", False); s.save(); self.assertFalse(SettingsStore(p).get("javascript"))
            with self.assertRaises(ValueError): s.set("javascript", "yes")
    def test_search_encoding_and_guard(self):
        self.assertEqual(search_url("a b&c"), "https://www.google.com/search?q=a%20b%26c")
        with self.assertRaises(ValueError): SearchEngine("bad", "javascript:%s").search_url("x")

if __name__ == "__main__": unittest.main()
