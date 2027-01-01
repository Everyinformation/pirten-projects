import unittest
from lineage_beauty.mapping import MappingConflictError, MappingResolver, MappingRule

class MappingTests(unittest.TestCase):
    def test_exact_and_wildcard_priority(self):
        resolver = MappingResolver([MappingRule('com.example.*', 'brand', 'rounded'), MappingRule('com.example.camera', 'camera', 'photo', priority=10)])
        self.assertEqual(resolver.resolve('com.example.camera').icon, 'camera')
        self.assertEqual(resolver.resolve('com.example.mail').source, 'com.example.*')
        self.assertEqual(resolver.resolve('org.other.app').icon, 'generic_app')

    def test_conflict_and_invalid_patterns(self):
        resolver = MappingResolver([MappingRule('com.example.app', 'one')])
        with self.assertRaises(MappingConflictError): resolver.add(MappingRule('com.example.app', 'two'))
        with self.assertRaises(ValueError): MappingRule('../evil', 'x')
        with self.assertRaises(ValueError): MappingRule('com.example.*.x', 'x')

    def test_invalid_package_resolution(self):
        with self.assertRaises(ValueError): MappingResolver().resolve('../../x')

if __name__ == '__main__': unittest.main()
