import unittest
from minibrowser.reader import readable_text, extract_links, find_in_page
class ReaderTests(unittest.TestCase):
    def test_strip_and_links(self):
        html='<nav>menu</nav><article><h1>Hello</h1><p>World <a href="https://e">link</a></p><script>bad()</script></article>'
        self.assertEqual(readable_text(html), 'Hello World link'); self.assertEqual(extract_links(html)[0].text, 'link')
    def test_find_positions(self):
        hits=find_in_page('Abc abc ABC','abc'); self.assertEqual([(x.start,x.end) for x in hits],[(0,3),(4,7),(8,11)]); self.assertEqual(len(find_in_page('Abc abc','abc',case_sensitive=True)),1); self.assertEqual(find_in_page('x',''),[])
if __name__ == '__main__': unittest.main()
