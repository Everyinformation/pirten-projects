import tempfile, unittest
from minibrowser.privacy import BlockList, CookiePolicy, PrivacyState, clear_data
from minibrowser.history import HistoryStore

class PrivacyTests(unittest.TestCase):
    def test_suffix_and_allowlist(self):
        b = BlockList({"ads.example"}); self.assertTrue(b.matches("https://x.ads.example/a")); b.allow("x.ads.example"); self.assertFalse(b.matches("x.ads.example")); self.assertTrue(b.matches("y.ads.example"))
    def test_cookie_private_and_clear(self):
        p = PrivacyState(private=True, cookies=CookiePolicy.BLOCK_THIRD_PARTY); self.assertTrue(p.should_send_cookie(same_site=True)); self.assertFalse(p.should_send_cookie(same_site=False))
        with tempfile.TemporaryDirectory() as d:
            h=HistoryStore(); h.add_visit("https://e.test"); self.assertTrue(clear_data({"history","cache"}, data_dir=d, history=h)); self.assertEqual(h.visit_count("https://e.test"),0); h.close()
    def test_bad_scope(self):
        with self.assertRaises(ValueError): clear_data({"nope"}, data_dir=tempfile.mkdtemp())

if __name__ == "__main__": unittest.main()
