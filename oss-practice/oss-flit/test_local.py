"""离线测试本仓库的 flit_core 配置解析和标准构建钩子。"""

import csv
import os
import sys
import tarfile
import unittest
from configparser import ConfigParser
from contextlib import redirect_stdout
from email.parser import BytesParser, Parser
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile


CORE_ROOT = Path(__file__).resolve().parent / "flit_core"
with patch.object(sys, "path", [str(CORE_ROOT), str(CORE_ROOT.parent), *sys.path]):
    from flit_core import buildapi, common, config
    from examples_local import ex05_compose, ex06_options

for module in (buildapi, common, config):
    if Path(module.__file__).resolve().parent != CORE_ROOT / "flit_core":
        raise ImportError(f"{module.__name__} 未从当前仓库加载")


PROJECT = """\
[build-system]
requires = ["flit_core >=3.11,<5"]
build-backend = "flit_core.buildapi"

[project]
name = "demo-pkg"
requires-python = ">=3.8"
dependencies = ["demo-dep>=1"]
"""
STATIC = 'version = "1.2.0"\ndescription = "Static summary"\n'
DYNAMIC = 'dynamic = ["version", "description"]\n'
DIST_INFO = "demo_pkg-1.2.0.dist-info"


class TestLocalFlit(unittest.TestCase):
    def setUp(self):
        # 后端以工作目录为项目根目录。先恢复原目录，再删除临时项目。
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(tmp.name)
        Path("dist").mkdir()
        self.toml = Path("pyproject.toml")
        self.toml.write_text(PROJECT + STATIC, encoding="utf-8")
        self.module = Path("demo_pkg.py")
        self.module.write_text("def main():\n    return 0\n", encoding="utf-8")

    def test_config_import_name_and_extras(self):
        self.toml.write_text(
            PROJECT + STATIC + '\n[project.optional-dependencies]\nTest_Tools = ["demo-check"]\n',
            encoding="utf-8",
        )
        info = config.read_flit_config(self.toml)
        self.assertEqual(info.metadata["name"], "demo-pkg")
        self.assertEqual(info.module, "demo_pkg")
        self.assertEqual(info.reqs_by_extra["test-tools"], ["demo-check"])

    def test_empty_config_requires_project_table(self):
        for content in ("", " \n\t", "# comment only\n"):
            with self.subTest(content=content):
                self.toml.write_text(content, encoding="utf-8")
                with self.assertRaisesRegex(config.ConfigError, r"No \[project\] table"):
                    buildapi.get_requires_for_build_wheel()

    def test_invalid_project_names(self):
        for name in ("", " ", "-demo", "demo.", "demo@pkg"):
            with self.subTest(name=name):
                self.toml.write_text(f'[project]\nname = "{name}"\n' + STATIC, encoding="utf-8")
                with self.assertRaisesRegex(config.ConfigError, "name .*is not valid"):
                    config.read_flit_config(self.toml)

    def test_minimal_project_with_empty_module_and_no_dependencies(self):
        # 单字符发行名、版本 0 和空模块在静态元数据下都有效。
        self.module.rename("x.py")
        Path("x.py").write_bytes(b"")
        self.toml.write_text(
            '[project]\nname = "x"\nversion = "0"\ndescription = "Minimal"\n'
            'dependencies = []\ndynamic = []\n',
            encoding="utf-8",
        )
        filename = buildapi.build_wheel("dist", config_settings=None, metadata_directory=None)
        with ZipFile(Path("dist") / filename) as wheel:
            self.assertEqual(wheel.read("x.py"), b"")
            metadata = BytesParser().parsebytes(wheel.read("x-0.dist-info/METADATA"))
            self.assertEqual(metadata["Version"], "0")
            self.assertNotIn("Requires-Dist", metadata)

    def check_build_requirements(self, expected):
        hooks = {
            "wheel": buildapi.get_requires_for_build_wheel,
            "sdist": buildapi.get_requires_for_build_sdist,
            "editable": buildapi.get_requires_for_build_editable,
        }
        for target, hook in hooks.items():
            with self.subTest(target=target):
                self.assertEqual(hook(), expected)

    def test_static_metadata_needs_no_extra_build_dependencies(self):
        self.check_build_requirements([])

    def test_literal_version_and_docstring_without_import(self):
        self.toml.write_text(PROJECT + DYNAMIC, encoding="utf-8")
        self.module.write_text(
            '"""First line\nMore details."""\n'
            '__version__ = "2.0"\n'
            'raise AssertionError("不应执行模块")\n',
            encoding="utf-8",
        )
        self.check_build_requirements([])
        info = buildapi.prepare_metadata_for_build_wheel("dist")
        metadata = BytesParser().parsebytes((Path("dist") / info / "METADATA").read_bytes())
        self.assertEqual(metadata["Version"], "2.0")
        self.assertEqual(metadata["Summary"], "First line")

    def test_computed_version_requests_runtime_dependencies(self):
        self.toml.write_text(PROJECT + DYNAMIC, encoding="utf-8")
        self.module.write_text(
            '"""Summary"""\n__version__ = ".".join(["1", "2"])\n', encoding="utf-8"
        )
        self.check_build_requirements(["demo-dep>=1"])

    def test_missing_or_empty_dynamic_version_leaves_no_wheel(self):
        self.toml.write_text(PROJECT + DYNAMIC, encoding="utf-8")
        for assignment in ("", "__version__ = None", '__version__ = ""'):
            with self.subTest(assignment=assignment):
                self.module.write_text(f'"""Summary"""\n{assignment}\n', encoding="utf-8")
                with self.assertRaises(common.NoVersionError):
                    buildapi.build_wheel("dist")
                self.assertEqual(list(Path("dist").iterdir()), [])

    def test_numeric_dynamic_version_requires_string(self):
        self.toml.write_text(PROJECT + DYNAMIC, encoding="utf-8")
        self.module.write_text('"""Summary"""\n__version__ = 123\n', encoding="utf-8")
        with self.assertRaisesRegex(common.InvalidVersion, "must be a string"):
            buildapi.prepare_metadata_for_build_wheel("dist")

    def test_blank_dynamic_docstring(self):
        self.toml.write_text(PROJECT + DYNAMIC, encoding="utf-8")
        for docstring in ("", "   ", "\t\n"):
            with self.subTest(docstring=docstring):
                self.module.write_text(f'{docstring!r}\n__version__ = "1.0"\n', encoding="utf-8")
                with self.assertRaises(common.NoDocstringError):
                    buildapi.prepare_metadata_for_build_wheel("dist")

    def test_large_version_component_keeps_all_digits(self):
        version = f"{2**128 + 1}.0"
        self.toml.write_text(
            PROJECT + f'version = "{version}"\ndescription = "Large version"\n',
            encoding="utf-8",
        )
        info = buildapi.prepare_metadata_for_build_wheel("dist")
        self.assertEqual(info, f"demo_pkg-{version}.dist-info")
        metadata = BytesParser().parsebytes((Path("dist") / info / "METADATA").read_bytes())
        self.assertEqual(metadata["Version"], version)

    def test_wheel_metadata_and_console_script(self):
        self.toml.write_text(
            PROJECT + STATIC + '\n[project.scripts]\ndemo = "demo_pkg:main"\n',
            encoding="utf-8",
        )
        info = buildapi.prepare_metadata_for_build_wheel("dist")
        self.assertEqual(info, DIST_INFO)
        directory = Path("dist") / info
        metadata = BytesParser().parsebytes((directory / "METADATA").read_bytes())
        self.assertEqual(metadata["Name"], "demo-pkg")
        self.assertEqual(metadata["Version"], "1.2.0")
        self.assertEqual(metadata["Requires-Dist"], "demo-dep>=1")
        scripts = ConfigParser()
        scripts.read(directory / "entry_points.txt", encoding="utf-8")
        self.assertEqual(scripts["console_scripts"]["demo"], "demo_pkg:main")

    def test_editable_metadata_matches_wheel(self):
        Path("editable").mkdir()
        wheel = Path("dist") / buildapi.prepare_metadata_for_build_wheel("dist")
        editable = Path("editable") / buildapi.prepare_metadata_for_build_editable("editable")
        self.assertEqual(editable.name, DIST_INFO)
        for name in ("METADATA", "WHEEL"):
            self.assertEqual((editable / name).read_bytes(), (wheel / name).read_bytes())

    def test_build_single_module_wheel(self):
        filename = buildapi.build_wheel("dist")
        self.assertEqual(filename, "demo_pkg-1.2.0-py3-none-any.whl")
        with ZipFile(Path("dist") / filename) as wheel:
            self.assertEqual(wheel.read("demo_pkg.py"), self.module.read_bytes())
            self.assertNotIn("demo_pkg.pth", wheel.namelist())
            for name in ("METADATA", "WHEEL", "RECORD"):
                self.assertIn(f"{DIST_INFO}/{name}", wheel.namelist())

    def test_wheel_timestamp_at_zip_lower_limit(self):
        # ZIP 时间从 1980-01-01 UTC 开始，精度为两秒。
        first = 315532800
        for epoch, second in ((0, 0), (first - 1, 0), (first, 0), (first + 2, 2)):
            with self.subTest(epoch=epoch):
                with patch.dict(os.environ, SOURCE_DATE_EPOCH=str(epoch)):
                    filename = buildapi.build_wheel("dist")
                with ZipFile(Path("dist") / filename) as wheel:
                    self.assertEqual(
                        {entry.date_time for entry in wheel.infolist()},
                        {(1980, 1, 1, 0, 0, second)},
                    )

    def test_src_package_includes_data_files(self):
        package = Path("src/demo_pkg")
        package.mkdir(parents=True)
        self.module.rename(package / "__init__.py")
        (package / "data.txt").write_bytes(b"example")
        with ZipFile(Path("dist") / buildapi.build_wheel("dist")) as wheel:
            self.assertIn("demo_pkg/__init__.py", wheel.namelist())
            self.assertEqual(wheel.read("demo_pkg/data.txt"), b"example")

    def test_editable_wheel_points_to_source(self):
        Path("src").mkdir()
        self.module.rename("src/demo_pkg.py")
        with ZipFile(Path("dist") / buildapi.build_editable("dist")) as wheel:
            source = wheel.read("demo_pkg.pth").decode("utf-8").strip()
            self.assertEqual(Path(source), Path("src").resolve())
            self.assertNotIn("demo_pkg.py", wheel.namelist())

    def test_sdist_file_selection(self):
        self.toml.write_text(
            PROJECT + STATIC + '\n[tool.flit.sdist]\ninclude = ["docs/"]\n'
            'exclude = ["docs/draft*.md"]\n',
            encoding="utf-8",
        )
        Path("docs").mkdir()
        Path("docs/guide.md").touch()
        Path("docs/draft.md").touch()
        filename = buildapi.build_sdist("dist")
        self.assertEqual(filename, "demo_pkg-1.2.0.tar.gz")
        with tarfile.open(Path("dist") / filename, "r:gz") as archive:
            names = archive.getnames()
            for name in ("demo_pkg.py", "pyproject.toml", "PKG-INFO", "docs/guide.md"):
                self.assertIn(f"demo_pkg-1.2.0/{name}", names)
            self.assertNotIn("demo_pkg-1.2.0/docs/draft.md", names)

    # 配置读取、字段校验和构建失败时的错误路径。
    def test_missing_pyproject_file(self):
        self.toml.unlink()
        with self.assertRaises(FileNotFoundError) as error:
            buildapi.get_requires_for_build_wheel()
        self.assertEqual(Path(error.exception.filename), self.toml)

    def test_malformed_toml(self):
        self.toml.write_text('[project]\nname = "unfinished\n', encoding="utf-8")
        with self.assertRaises(config.tomllib.TOMLDecodeError):
            config.read_flit_config(self.toml)

    def test_invalid_static_version(self):
        self.toml.write_text(
            PROJECT + 'version = "latest"\ndescription = "Demo"\n', encoding="utf-8"
        )
        with patch.dict(os.environ, FLIT_ALLOW_INVALID=""):
            with self.assertRaisesRegex(common.InvalidVersion, "latest.*PEP 440"):
                buildapi.prepare_metadata_for_build_wheel("dist")
        self.assertEqual(list(Path("dist").iterdir()), [])

    def test_static_and_dynamic_fields_conflict(self):
        for field in ("version", "description"):
            with self.subTest(field=field):
                self.toml.write_text(
                    PROJECT + STATIC + f'dynamic = ["{field}"]\n', encoding="utf-8"
                )
                with self.assertRaisesRegex(config.ConfigError, r"project\.dynamic must not"):
                    buildapi.get_requires_for_build_sdist()

    def test_dependencies_require_list_of_strings(self):
        for value in ('"demo-dep"', '["demo-dep", 42]'):
            with self.subTest(value=value):
                self.toml.write_text(
                    '[project]\nname = "demo-pkg"\n' + STATIC + f"dependencies = {value}\n",
                    encoding="utf-8",
                )
                with self.assertRaisesRegex(config.ConfigError, "dependencies.*list of strings"):
                    buildapi.get_requires_for_build_editable()

    def test_normalized_extra_names_cannot_collide(self):
        self.toml.write_text(
            PROJECT + STATIC + '[project.optional-dependencies]\n'
            'Test_Tools = ["checker"]\ntest-tools = ["runner"]\n',
            encoding="utf-8",
        )
        with self.assertRaisesRegex(config.ConfigError, "optional-dependencies group names clash"):
            config.read_flit_config(self.toml)

    def test_reserved_script_groups_rejected_as_entry_points(self):
        for group in ("console_scripts", "gui_scripts"):
            with self.subTest(group=group):
                self.toml.write_text(
                    PROJECT + STATIC + f'[project.entry-points.{group}]\ndemo = "demo_pkg:main"\n',
                    encoding="utf-8",
                )
                with self.assertRaisesRegex(config.ConfigError, r"Scripts.*project\.scripts"):
                    buildapi.prepare_metadata_for_build_editable("dist")

    def test_missing_readme_prevents_sdist(self):
        self.toml.write_text(PROJECT + STATIC + 'readme = "missing.md"\n', encoding="utf-8")
        with self.assertRaisesRegex(config.ConfigError, r"missing\.md does not exist"):
            buildapi.build_sdist("dist")
        self.assertEqual(list(Path("dist").iterdir()), [])

    def test_missing_module_prevents_wheel(self):
        self.module.unlink()
        with self.assertRaisesRegex(ValueError, "No file/folder found for module demo_pkg"):
            buildapi.build_wheel("dist")
        self.assertEqual(list(Path("dist").iterdir()), [])

    def test_ambiguous_module_prevents_editable_wheel(self):
        Path("src").mkdir()
        Path("src/demo_pkg.py").touch()
        with self.assertRaisesRegex(ValueError, "Multiple files or folders.*demo_pkg"):
            buildapi.build_editable("dist")
        self.assertEqual(list(Path("dist").iterdir()), [])

    def run_example(self, example):
        # 示例入口会调整导入路径，每次运行后恢复，避免影响其他测试。
        with patch.object(sys, "path", sys.path.copy()), redirect_stdout(StringIO()) as output:
            example.main()
        return output.getvalue()

    def test_ex05_record_handles_comma_in_filename(self):
        output = self.run_example(ex05_compose)
        self.assertIn("demo_pkg/prices,2026.csv", output)
        self.assertIn("清单共 5 项，已核对 4 个文件", output)

    def read_wheel_for_ex05(self):
        # 用真实 wheel 作为基准，只改动待测的清单字段。
        with ZipFile(Path("dist") / buildapi.build_wheel("dist")) as wheel:
            files = {name: wheel.read(name) for name in wheel.namelist()}
        record = files.pop(f"{DIST_INFO}/RECORD").decode("utf-8")
        return files, list(csv.reader(StringIO(record)))

    def assert_record_rejected(self, files, rows, reason):
        record = StringIO(newline="")
        csv.writer(record).writerows(rows)
        buffer = BytesIO()
        with ZipFile(buffer, "w") as wheel:
            for name, content in files.items():
                wheel.writestr(name, content)
            wheel.writestr(f"{DIST_INFO}/RECORD", record.getvalue())
        with redirect_stdout(StringIO()), self.assertRaisesRegex(ValueError, reason):
            ex05_compose.check_record(buffer)

    def test_ex05_record_checks_digest_and_size_independently(self):
        files, rows = self.read_wheel_for_ex05()
        module = next(row for row in rows if row[0] == "demo_pkg.py")
        checksum, size = module[1:]
        for field, values in (("digest", ["sha256=wrong", size]), ("size", [checksum, "0"])):
            with self.subTest(field=field):
                module[1:] = values
                self.assert_record_rejected(files, rows, r"demo_pkg\.py 的摘要或大小不匹配")

    def test_ex05_record_rejects_missing_and_duplicate_paths(self):
        files, rows = self.read_wheel_for_ex05()
        for case, changed in (("missing", rows[1:]), ("duplicate", rows + [rows[0]])):
            with self.subTest(case=case):
                self.assert_record_rejected(files, changed, "文件列表不一致或存在重复路径")

    def test_ex05_record_own_fields_must_be_empty(self):
        files, rows = self.read_wheel_for_ex05()
        own = next(row for row in rows if row[0] == f"{DIST_INFO}/RECORD")
        for checksum, size in (("sha256=wrong", ""), ("", "0")):
            with self.subTest(checksum=checksum, size=size):
                own[1:] = [checksum, size]
                self.assert_record_rejected(files, rows, "RECORD 自身的摘要和大小应为空")

    def test_ex06_custom_import_and_external_data_in_wheel(self):
        output = self.run_example(ex06_options)
        lines = output.splitlines()
        self.assertIn("Name: monthly-reports", lines)
        self.assertIn("Import-Name: demo_tools.reports", lines)
        self.assertIn("Import-Namespace: demo_tools", lines)
        self.assertIn("src/demo_tools/reports.py → demo_tools/reports.py", output)
        self.assertIn("monthly_reports-0.1.0.data/data/share/monthly-reports/template.csv", output)

    def test_ex06_config_resolves_module_and_data_directory(self):
        self.toml.write_text(ex06_options.CONFIG, encoding="utf-8")
        Path("assets").mkdir()
        info = config.read_flit_config(self.toml)
        self.assertEqual(info.module, "demo_tools.reports")
        self.assertEqual(info.metadata["import_namespace"], ["demo_tools"])
        self.assertEqual(info.data_directory, Path("assets"))

    def test_ex06_missing_external_data_directory(self):
        self.toml.write_text(ex06_options.CONFIG, encoding="utf-8")
        with self.assertRaisesRegex(config.ConfigError, r"external-data\.directory.*directory"):
            buildapi.build_wheel("dist")
        self.assertEqual(list(Path("dist").iterdir()), [])

    def test_unicode_readme_formats(self):
        cases = (
            ("说明.md", "text/markdown", "# 中文说明\n\n你好，世界！🌏"),
            ("指南.rst", "text/x-rst", "Guide\n=====\n\n欢迎来到 café。"),
            ("简介.txt", "text/plain", "问候语：こんにちは"),
        )
        self.module.write_text('"""多语言工具"""\n__version__ = "1.2.0"\n', encoding="utf-8")
        for filename, content_type, body in cases:
            with self.subTest(readme=filename):
                Path(filename).write_text(body, encoding="utf-8")
                self.toml.write_text(PROJECT + DYNAMIC + f'readme = "{filename}"\n', encoding="utf-8")
                with ZipFile(Path("dist") / buildapi.build_wheel("dist")) as wheel:
                    raw = wheel.read(f"{DIST_INFO}/METADATA").decode("utf-8")
                metadata = Parser().parsestr(raw)
                self.assertEqual(metadata["Summary"], "多语言工具")
                self.assertEqual(metadata["Description-Content-Type"], content_type)
                self.assertEqual(metadata.get_payload().rstrip("\n"), body)

    def test_unicode_resource_bytes_and_record_sizes(self):
        # 两种 café 写法显示相似，但组合重音会多占一个 UTF-8 字节。
        cases = (
            ("空文件.txt", "", 0),
            ("普通 文本.txt", "Hello", 5),
            ("预组字符.txt", "café", 5),
            ("组合字符.txt", "cafe\u0301", 6),
            ("问候,中文.txt", "你好，世界！🌏", 22),
        )
        resources = Path("demo_pkg/资源")
        resources.mkdir(parents=True)
        self.module.rename("demo_pkg/__init__.py")
        for filename, text, _ in cases:
            (resources / filename).write_text(text, encoding="utf-8")

        with ZipFile(Path("dist") / buildapi.build_wheel("dist")) as wheel:
            record = wheel.read(f"{DIST_INFO}/RECORD").decode("utf-8")
            rows = list(csv.reader(StringIO(record)))
            for filename, text, size in cases:
                with self.subTest(resource=filename):
                    path = (resources / filename).as_posix()
                    self.assertEqual(wheel.read(path), text.encode("utf-8"))
                    self.assertEqual([row[2] for row in rows if row[0] == path], [str(size)])


if __name__ == "__main__":
    unittest.main()
