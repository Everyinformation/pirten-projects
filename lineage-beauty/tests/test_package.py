import unittest
import zipfile
from io import BytesIO
from lineage_beauty.package import build_zip, inspect_zip

class PackageTests(unittest.TestCase):
    def test_deterministic_bytes_and_manifest(self):
        files = {'module.prop': b'name=demo\n', 'res/values/colors.xml': b'<resources/>\n'}
        first, second = build_zip(files), build_zip(files)
        self.assertEqual(first, second)
        with zipfile.ZipFile(BytesIO(first)) as archive:
            self.assertEqual(archive.namelist(), ['META-INF/manifest.sha256', 'module.prop', 'res/values/colors.xml'])
            self.assertEqual(archive.getinfo('module.prop').date_time, (1980, 1, 1, 0, 0, 0))
            manifest = archive.read('META-INF/manifest.sha256').decode()
            self.assertIn('module.prop', manifest)

    def test_rejects_unsafe_and_empty_inputs(self):
        with self.assertRaises(ValueError): build_zip({})
        with self.assertRaises(ValueError): build_zip({'../evil': b'x'})
        with self.assertRaises(ValueError): build_zip({'/absolute': b'x'})
        with self.assertRaises(ValueError): build_zip({'META-INF/manifest.sha256': b'x'})
        with self.assertRaises(TypeError): build_zip({'ok': 'text'})

    def test_inspect(self):
        info = inspect_zip(build_zip({'a.txt': b'abc'}))
        self.assertEqual(len(info), 2)
        self.assertEqual(info['a.txt'], 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad')

if __name__ == '__main__': unittest.main()
