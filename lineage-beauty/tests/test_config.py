import unittest
from lineage_beauty.config import ThemeBundle, bundle_from_dict, dump_json, dump_toml, load_json, load_toml
from lineage_beauty.mapping import MappingResolver, MappingRule
from lineage_beauty.model import Color, ThemeConfig

class ConfigTests(unittest.TestCase):
    def setUp(self):
        theme = ThemeConfig('demo', Color.parse('#336699'), metadata={'owner': 'test'})
        self.bundle = ThemeBundle(theme, MappingResolver([MappingRule('com.example.*', 'brand')]))

    def test_json_round_trip(self):
        restored = load_json(dump_json(self.bundle))
        self.assertEqual(restored.theme, self.bundle.theme)
        self.assertEqual(restored.mappings.rules, self.bundle.mappings.rules)

    def test_toml_round_trip(self):
        restored = load_toml(dump_toml(self.bundle))
        self.assertEqual(restored.theme.name, 'demo')
        self.assertEqual(restored.mappings.resolve('com.example.mail').icon, 'brand')

    def test_v0_migration_and_future_rejection(self):
        old = bundle_from_dict({'name': 'old', 'colour': '#000000'})
        self.assertEqual(old.theme.mode, 'dark')
        with self.assertRaises(ValueError): bundle_from_dict({'schema_version': 99})

    def test_invalid_json(self):
        with self.assertRaises(ValueError): load_json('{oops')

if __name__ == '__main__': unittest.main()
