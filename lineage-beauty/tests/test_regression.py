import unittest
from io import BytesIO
from xml.etree import ElementTree
import zipfile

from lineage_beauty.config import ThemeBundle, bundle_from_dict, dump_json, load_json
from lineage_beauty.mapping import MappingResolver
from lineage_beauty.model import Color, ThemeConfig
from lineage_beauty.package import build_zip
from lineage_beauty.palette import Palette
from lineage_beauty.resources import generate_overlay

class RegressionTests(unittest.TestCase):
    def test_extreme_seeds_produce_parseable_xml(self):
        for seed in ('#000000', '#FFFFFF', '#FF000080'):
            theme = ThemeConfig('edge_theme', Color.parse(seed))
            files = generate_overlay(theme, Palette.generate(theme.seed, 'auto'))
            for name in ('res/values/colors.xml', 'res/values/styles.xml', 'res/values/dimens.xml'):
                root = ElementTree.fromstring(files[name])
                self.assertEqual(root.tag, 'resources')

    def test_config_json_unicode_round_trip(self):
        theme = ThemeConfig('unicode_theme', Color.parse('#123456'), metadata={'label': '夜色'})
        bundle = ThemeBundle(theme, MappingResolver())
        self.assertEqual(load_json(dump_json(bundle)).theme.metadata['label'], '夜色')

    def test_zip_manifest_hashes_match(self):
        data = build_zip({'x': b'payload'})
        with zipfile.ZipFile(BytesIO(data)) as archive:
            manifest = archive.read('META-INF/manifest.sha256').decode().strip()
            digest, name = manifest.split('  ')
            self.assertEqual(name, 'x')
            import hashlib
            self.assertEqual(digest, hashlib.sha256(archive.read(name)).hexdigest())

if __name__ == '__main__': unittest.main()

class AuditOneRegressionTests(unittest.TestCase):
    def test_rejects_ambiguous_and_unsafe_extension_paths(self):
        from lineage_beauty.extensions import ExtensionError, GeneratorRegistry
        theme = ThemeConfig('audit_theme', Color.parse('#336699'))
        bundle = ThemeBundle(theme, MappingResolver())
        registry = GeneratorRegistry()
        registry.register('unsafe_gen', lambda b, p: {'a//b': b'x'})
        with self.assertRaises(ExtensionError): registry.run(bundle, Palette.generate(theme.seed))

    def test_rejects_double_separator_archive_path(self):
        with self.assertRaises(ValueError): build_zip({'a//b': b'x'})

class AuditTwoRegressionTests(unittest.TestCase):
    def test_config_rejects_coercion_and_nonstandard_json(self):
        from lineage_beauty.config import load_json
        with self.assertRaises(ValueError): load_json('{"name":"x","seed":"#000000","components":[],"mappings":[],"metadata":{},"mode":"dark","fallback":{"icon":"generic_app","style":"default"},"enabled":NaN}')
        raw = {'name': 'x', 'seed': '#000000', 'mode': 'dark', 'components': [{'name': 'c', 'background': '#000000', 'foreground': '#FFFFFF', 'enabled': 'false'}], 'mappings': [], 'metadata': {}, 'fallback': {'icon': 'generic_app', 'style': 'default'}}
        with self.assertRaises(ValueError): bundle_from_dict(raw)

    def test_model_copies_metadata_and_components(self):
        metadata = {'owner': 'local'}
        components = []
        theme = ThemeConfig('stable', Color.parse('#000000'), components=components, metadata=metadata)
        metadata['owner'] = 'changed'
        components.append('bad')
        self.assertEqual(theme.metadata['owner'], 'local')
        self.assertEqual(theme.components, ())
