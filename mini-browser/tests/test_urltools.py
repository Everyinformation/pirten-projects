import unittest
from minibrowser.urltools import URLSecurityError, normalize_input, is_allowed_url

class URLTests(unittest.TestCase):
    def test_bare_domain_and_idna(self):
        self.assertEqual(normalize_input("例え.テスト").value, "https://xn--r8jz45g.xn--zckzah/")

    def test_search_encodes(self):
        result = normalize_input("cats and dogs")
        self.assertTrue(result.is_search)
        self.assertIn("cats%20and%20dogs", result.value)

    def test_allowed_and_dangerous_schemes(self):
        self.assertEqual(normalize_input("HTTP://Example.com/a").value, "http://example.com/a")
        for value in ("javascript:alert(1)", "data:text/html,x", "vbscript:msgbox(1)"):
            with self.assertRaises(URLSecurityError):
                normalize_input(value)

    def test_file_guard(self):
        self.assertEqual(normalize_input("file:///tmp/a b").value, "file:///tmp/a%20b")
        with self.assertRaises(URLSecurityError):
            normalize_input("file:///tmp/../secret")

    def test_about_guard(self):
        self.assertEqual(normalize_input("about:blank").value, "about:blank")
        with self.assertRaises(URLSecurityError):
            normalize_input("about:config")

    def test_invalid_search_template(self):
        with self.assertRaises(ValueError):
            normalize_input("hello world", "javascript:%s")

    def test_predicate(self):
        self.assertTrue(is_allowed_url("https://example.com"))
        self.assertFalse(is_allowed_url("javascript:bad"))

if __name__ == "__main__": unittest.main()
