from pathlib import Path
import unittest
class PackagingTests(unittest.TestCase):
    def test_required_packaging_files(self):
        for name in ['packaging/minibrowser.spec','packaging/build-windows.ps1','packaging/build-linux.sh','packaging/build-android.sh','packaging/build-android.bat','packaging/minibrowser.desktop','packaging/build-zipapp.py','packaging/version.json','icons/minibrowser.xpm']:
            self.assertTrue(Path(name).exists(), name)
if __name__=='__main__': unittest.main()
