import json, tempfile, unittest
from pathlib import Path
from minibrowser.tabs import TabManager
from minibrowser.session import load_session, save_session

class TabSessionTests(unittest.TestCase):
    def test_tabs_navigation_pin_and_reopen(self):
        m = TabManager(); first = m.active
        first.navigate("https://one.example"); first.navigate("https://two.example")
        self.assertEqual(first.back(), "https://one.example")
        self.assertTrue(m.pin(first.tab_id)); self.assertIsNone(m.close(first.tab_id))
        second = m.add("https://second.example"); m.close(second.tab_id)
        self.assertEqual(m.reopen_last_closed().url, "https://second.example")

    def test_save_restore_and_corrupt(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "session.json"; m = TabManager(); m.add("https://example.com", pinned=True); save_session(m,p)
            loaded = load_session(p); self.assertEqual(len(loaded.tabs), 2); self.assertTrue(loaded.tabs[1].pinned)
            p.write_text('{bad', encoding='utf-8'); self.assertEqual(len(load_session(p).tabs), 1)
            p.write_text(json.dumps({"tabs": ["bad", {"url": 3}]})); self.assertEqual(len(load_session(p).tabs), 1)

if __name__ == "__main__": unittest.main()
