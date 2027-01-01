from pathlib import Path
import re, unittest
from minibrowser.downloads import sanitize_filename
class CrossPlatformAuditTests(unittest.TestCase):
    def test_windows_and_posix_filename_separators(self):
        self.assertNotIn('\\', sanitize_filename(r'..\\secret\\file.txt')); self.assertNotIn('/', sanitize_filename('../secret/file.txt'))
    def test_manifest_permissions_minimal(self):
        manifest=Path('android/app/src/main/AndroidManifest.xml').read_text()
        permissions=re.findall(r'<uses-permission[^>]+android:name="([^"]+)"', manifest)
        self.assertEqual(permissions, ['android.permission.INTERNET']); self.assertIn('android:exported="true"',manifest)
    def test_scripts_anchor_to_repository(self):
        linux=Path('packaging/build-linux.sh').read_text(); windows=Path('packaging/build-windows.ps1').read_text()
        self.assertIn('dirname "$0"',linux); self.assertIn('Set-Location',windows)
if __name__=='__main__': unittest.main()
