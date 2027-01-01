import unittest
from lineage_beauty.model import Color, ThemeConfig
from lineage_beauty.palette import Palette
from lineage_beauty.resources import generate_overlay, generate_module_prop

class ResourceTests(unittest.TestCase):
    def setUp(self):
        self.theme = ThemeConfig('night_demo', Color.parse('#336699'))
        self.palette = Palette.generate(self.theme.seed, self.theme.mode)

    def test_overlay_files_and_xml(self):
        files = generate_overlay(self.theme, self.palette)
        self.assertEqual(set(files), {'res/values/colors.xml', 'res/values/styles.xml', 'res/values/dimens.xml', 'module.prop', 'customize.sh'})
        colors = files['res/values/colors.xml'].decode()
        self.assertTrue(colors.startswith('<?xml version="1.0"'))
        self.assertIn('lb_night_demo_accent', colors)
        self.assertNotIn('&quot;', files['res/values/styles.xml'].decode())

    def test_metadata_rejects_newline(self):
        with self.assertRaises(ValueError): generate_module_prop(self.theme, author='bad\nvalue')
        with self.assertRaises(ValueError): generate_module_prop(self.theme, module_id='../../evil')

if __name__ == '__main__': unittest.main()
