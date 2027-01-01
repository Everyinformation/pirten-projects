import unittest
from lineage_beauty.model import Color, ComponentConfig, ThemeConfig, validate_package_name

class ModelTests(unittest.TestCase):
    def test_color_parse_and_hex(self):
        self.assertEqual(Color.parse('#1234aB').to_hex(), '#1234AB')
        self.assertEqual(Color.parse('#1234aB80').alpha, 0x80)
        with self.assertRaises(ValueError): Color.parse('123456')
        with self.assertRaises(ValueError): Color.parse('#12345')

    def test_contrast_ratio(self):
        self.assertAlmostEqual(Color.parse('#000000').contrast_ratio(Color.parse('#FFFFFF')), 21.0)
        self.assertGreater(Color.parse('#FFFFFF').contrast_ratio(Color.parse('#777777')), 4.4)

    def test_component_and_theme_validation(self):
        component = ComponentConfig('title', Color.parse('#000000'), Color.parse('#FFFFFF'))
        theme = ThemeConfig('demo_theme', Color.parse('#336699'), components=(component,))
        self.assertEqual(theme.resource_prefix, 'lb_demo_theme')
        with self.assertRaises(ValueError): ThemeConfig('Bad', Color.parse('#000000'))
        with self.assertRaises(ValueError): ThemeConfig('demo', Color.parse('#000000'), components=(component, component))
        with self.assertRaises(ValueError): ComponentConfig('title', Color.parse('#000000'), Color.parse('#333333'))

    def test_package_name(self):
        self.assertEqual(validate_package_name('com.example.app'), 'com.example.app')
        with self.assertRaises(ValueError): validate_package_name('../evil')

if __name__ == '__main__': unittest.main()
