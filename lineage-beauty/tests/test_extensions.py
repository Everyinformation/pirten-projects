import unittest
from lineage_beauty.config import ThemeBundle
from lineage_beauty.extensions import ExtensionError, GeneratorRegistry
from lineage_beauty.mapping import MappingResolver
from lineage_beauty.model import Color, ThemeConfig
from lineage_beauty.palette import Palette

class ExtensionTests(unittest.TestCase):
    def setUp(self):
        theme = ThemeConfig('demo', Color.parse('#336699'))
        self.bundle = ThemeBundle(theme, MappingResolver())
        self.palette = Palette.generate(theme.seed)

    def test_register_run_and_order(self):
        registry = GeneratorRegistry()
        registry.register('zeta_gen', lambda b, p: {'z.txt': b'z'})
        registry.register('alpha_gen', lambda b, p: {'a.txt': b'a'})
        self.assertEqual(registry.names(), ('alpha_gen', 'zeta_gen'))
        self.assertEqual(list(registry.run(self.bundle, self.palette)), ['a.txt', 'z.txt'])

    def test_reject_duplicate_collision_and_bad_output(self):
        registry = GeneratorRegistry()
        registry.register('one_gen', lambda b, p: {'same': b'1'})
        with self.assertRaises(ExtensionError): registry.register('one_gen', lambda b, p: {})
        registry.register('two_gen', lambda b, p: {'same': b'2'})
        with self.assertRaises(ExtensionError): registry.run(self.bundle, self.palette)
        with self.assertRaises(ExtensionError): registry.register('Bad', lambda b, p: {})

if __name__ == '__main__': unittest.main()
