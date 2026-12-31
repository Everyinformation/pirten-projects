"""在项目根目录运行 python3 -B -m unittest -v test_local。"""

import csv
import json
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

from examples_local import ex05_compose, ex06_options
from examples_local.ex01_basic import _prepare_local_import

_prepare_local_import()
import importlib_metadata as md  # noqa: E402


class TestLocalMetadata(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(cls.enterClassContext(TemporaryDirectory()))
        info = cls.root / 'demo_tools-1.2.3.dist-info'
        info.mkdir()
        (info / 'METADATA').write_text(
            'Metadata-Version: 2.1\n'
            'Name: demo-tools\n'
            'Version: 1.2.3\n'
            'Summary: Local demo\n'
            'Requires-Dist: widget>=2\n'
            'Requires-Dist: helper\n',
            encoding='utf-8',
        )
        (info / 'entry_points.txt').write_text(
            '[console_scripts]\n'
            'demo = demo_lib:main\n'
            'other = demo_lib:other\n'
            '[demo.plugins]\n'
            'demo = demo_lib:plugin\n',
            encoding='utf-8',
        )
        (info / 'top_level.txt').write_text('demo_lib\n', encoding='utf-8')
        (cls.root / 'demo_lib.py').write_bytes(b'def main(): pass\n')
        (info / 'RECORD').write_text('demo_lib.py,,17\n', encoding='utf-8')

        # 只限定发行包搜索范围，保留 Python 自身的模块导入路径。
        cls.enterClassContext(
            patch.object(md.DistributionFinder.Context, 'path', [str(cls.root)])
        )

    def test_version(self):
        self.assertEqual(md.version('demo-tools'), '1.2.3')

    def test_metadata(self):
        metadata = md.metadata('demo-tools')
        self.assertEqual(metadata['Summary'], 'Local demo')
        self.assertEqual(metadata.get_all('Requires-Dist'), ['widget>=2', 'helper'])

    def test_distribution(self):
        dist = md.distribution('demo-tools')
        self.assertEqual(dist.name, 'demo-tools')
        self.assertEqual(dist.version, '1.2.3')
        self.assertEqual(dist.locate_file('demo_lib.py'), self.root / 'demo_lib.py')

    def test_distributions(self):
        found = md.distributions(path=[str(self.root)])
        self.assertEqual([dist.name for dist in found], ['demo-tools'])

    def test_requires(self):
        self.assertEqual(md.requires('demo-tools'), ['widget>=2', 'helper'])

    def test_files(self):
        (file,) = md.files('demo-tools')
        self.assertEqual(str(file), 'demo_lib.py')
        self.assertEqual(file.size, 17)
        self.assertEqual(file.read_text(), 'def main(): pass\n')

    def test_entry_points(self):
        (entry,) = md.entry_points(group='console_scripts', name='demo')
        self.assertEqual(entry.value, 'demo_lib:main')
        self.assertEqual(entry.dist.name, 'demo-tools')

    def test_packages_distributions(self):
        self.assertEqual(md.packages_distributions(), {'demo_lib': ['demo-tools']})

    def test_empty_name(self):
        with self.assertRaises(ValueError):
            md.version('')

    def test_none_name(self):
        with self.assertRaises(ValueError):
            md.distribution(None)
        # 枚举时 None 表示不限名称。
        found = md.distributions(name=None)
        self.assertEqual([dist.name for dist in found], ['demo-tools'])

    def test_unknown_distribution(self):
        with self.assertRaises(md.PackageNotFoundError) as caught:
            md.version('missing-demo')
        self.assertEqual(caught.exception.name, 'missing-demo')

    def test_long_mixed_separators(self):
        name = 'DEMO' + '._-' * 4096 + 'TOOLS'
        self.assertEqual(md.version(name), '1.2.3')

    def test_empty_search_path(self):
        self.assertEqual(list(md.distributions(path=[])), [])

    def test_no_matching_entry_points(self):
        # 两个条件单独都有匹配项，但没有入口点同时满足它们。
        matches = md.entry_points(group='demo.plugins', name='other')
        self.assertEqual(len(matches), 0)

    def test_missing_metadata_field(self):
        metadata = md.metadata('demo-tools')
        self.assertIsNone(metadata.get('License'))
        with self.assertRaises(KeyError):
            metadata['License']

    def test_version_rejects_non_string_name(self):
        with self.assertRaises(TypeError):
            md.version(123)

    def test_distributions_rejects_context_with_extra_arguments(self):
        context = md.DistributionFinder.Context(path=[str(self.root)])
        with self.assertRaisesRegex(ValueError, 'context'):
            list(md.distributions(context=context, name='demo-tools'))

    def test_entry_points_rejects_dist_filter(self):
        dist = md.distribution('demo-tools')
        with self.assertRaisesRegex(ValueError, 'dist'):
            md.entry_points(dist=dist)

    def test_unknown_entry_point_name(self):
        entries = md.entry_points(group='console_scripts')
        with self.assertRaises(KeyError) as caught:
            _ = entries['missing-command']
        self.assertEqual(caught.exception.args, ('missing-command',))


class TestIncompleteDistribution(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.info = root / 'minimal-1.0.dist-info'
        self.info.mkdir()
        self.dist = md.Distribution.at(self.info)

    def test_missing_metadata_file(self):
        with self.assertRaises(md.MetadataNotFound):
            _ = self.dist.metadata

    def test_missing_optional_records(self):
        (self.info / 'METADATA').write_text(
            'Metadata-Version: 2.1\nName: minimal\nVersion: 1.0\n', encoding='utf-8'
        )
        self.assertIsNone(self.dist.requires)
        self.assertIsNone(self.dist.files)
        self.assertEqual(len(self.dist.entry_points), 0)

    def test_record_lists_only_missing_files(self):
        (self.info / 'RECORD').write_text('deleted.py,,0\n', encoding='utf-8')
        self.assertEqual(self.dist.files, [])

    def test_missing_file_returns_none(self):
        self.assertIsNone(self.dist.read_text('missing.txt'))

    def test_metadata_without_required_version(self):
        (self.info / 'METADATA').write_text(
            'Metadata-Version: 2.1\nName: minimal\n', encoding='utf-8'
        )
        with self.assertRaisesRegex(KeyError, 'Version') as caught:
            _ = self.dist.version
        self.assertIn(self.info.name, str(caught.exception))

    def test_invalid_entry_point_reference(self):
        (self.info / 'entry_points.txt').write_text(
            '[console_scripts]\nbroken = bad-module:main\n', encoding='utf-8'
        )
        # 读取声明时保留原值，访问模块名时才校验引用格式。
        entry = self.dist.entry_points['broken']
        self.assertEqual(entry.value, 'bad-module:main')
        with self.assertRaisesRegex(ValueError, 'Invalid object reference'):
            _ = entry.module

    def test_non_numeric_record_size(self):
        (self.info / 'RECORD').write_text('demo.py,,large\n', encoding='utf-8')
        with self.assertRaises(ValueError):
            _ = self.dist.files

    def test_malformed_origin_json(self):
        (self.info / 'direct_url.json').write_text('{"url":', encoding='utf-8')
        with self.assertRaises(json.JSONDecodeError):
            _ = self.dist.origin


class TestWheelExamples(unittest.TestCase):
    def run_example(self, example):
        output = StringIO()
        # 示例会将仓库根目录插入 sys.path，运行结束后恢复原路径。
        with patch.object(sys, 'path', sys.path.copy()), redirect_stdout(output):
            example.main()
        return output.getvalue()

    def use_temp_data(self, example):
        root = Path(self.enterContext(TemporaryDirectory()))
        data = root / 'tests' / 'data'
        data.mkdir(parents=True)
        # 让示例按原有的相对路径读取临时数据，保留真实的查询逻辑。
        script = root / 'examples_local' / Path(example.__file__).name
        self.enterContext(patch.object(example, '__file__', str(script)))
        return data

    def test_ex05_wheel_summary(self):
        rows = csv.reader(StringIO(self.run_example(ex05_compose)))
        self.assertEqual(
            list(rows),
            [
                ['wheel', 'name', 'version', 'files', 'uncompressed_bytes'],
                ['example-21.12-py3-none-any.whl', 'example', '21.12', '6', '850'],
                ['example2-1.0.0-py3-none-any.whl', 'example2', '1.0.0', '5', '590'],
            ],
        )

    def test_ex05_empty_directory_keeps_header(self):
        self.use_temp_data(ex05_compose)
        self.assertEqual(
            self.run_example(ex05_compose),
            'wheel,name,version,files,uncompressed_bytes\n',
        )

    def test_ex05_counts_uncompressed_files_only(self):
        data = self.use_temp_data(ex05_compose)
        wheel = data / 'sample-1.0-py3-none-any.whl'
        metadata = b'Name: sample\nVersion: 1.0\n'
        payload = b'x' * 1024
        with ZipFile(wheel, 'w', compression=ZIP_DEFLATED) as archive:
            archive.mkdir('sample/')
            archive.writestr('sample/data.txt', payload)
            archive.writestr('sample-1.0.dist-info/METADATA', metadata)

        (row,) = csv.DictReader(StringIO(self.run_example(ex05_compose)))
        self.assertEqual(int(row['files']), 2)
        self.assertEqual(int(row['uncompressed_bytes']), len(metadata) + len(payload))

    def test_ex06_search_scope_and_name(self):
        lines = self.run_example(ex06_options).splitlines()
        self.assertEqual(
            lines,
            [
                "全部发行包 ['example', 'example2']",
                "name='EXAMPLE' -> example 21.12",
                "example:main -> ['Example', 'example']",
            ],
        )

    def test_ex06_filters_group_module_and_attribute(self):
        data = self.use_temp_data(ex06_options)
        wheel = data / 'example-1.0-py3-none-any.whl'
        with ZipFile(wheel, 'w') as archive:
            archive.writestr(
                'example-1.0.dist-info/METADATA', 'Name: example\nVersion: 1.0\n'
            )
            archive.writestr(
                'example-1.0.dist-info/entry_points.txt',
                '[console_scripts]\n'
                'run = example:main\n'
                'alias = example:main\n'
                'wrong_module = other:main\n'
                'wrong_attr = example:other\n'
                '[plugins]\n'
                'wrong_group = example:main\n',
            )

        lines = self.run_example(ex06_options).splitlines()
        self.assertEqual(lines[-1], "example:main -> ['alias', 'run']")


if __name__ == '__main__':
    unittest.main()
