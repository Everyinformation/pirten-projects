import importlib, unittest
class DesktopTests(unittest.TestCase):
    def test_import_is_headless(self):
        mod=importlib.import_module('desktop.browser'); self.assertTrue(hasattr(mod,'BrowserWindow')); self.assertFalse(hasattr(mod,'app'))
if __name__=='__main__': unittest.main()
