"""本地 packaging 核心 API 测试。运行 python3 -I -B -S test_local.py -v。"""

import csv
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from operator import itemgetter
from pathlib import Path
from unittest.mock import patch

SRC = Path(__file__).resolve().parent / "src"
sys.dont_write_bytecode = True
sys.path[:0] = [str(SRC), str(SRC.parent)]

import packaging
from examples_local import ex05_compose, ex06_options
from packaging.errors import ExceptionGroup
from packaging.markers import (
    InvalidMarker,
    Marker,
    UndefinedComparison,
    UndefinedEnvironmentName,
)
from packaging.metadata import InvalidMetadata, Metadata
from packaging.requirements import InvalidRequirement, Requirement
from packaging.specifiers import InvalidSpecifier, Specifier, SpecifierSet
from packaging.tags import (
    InvalidTag,
    Tag,
    TooManyTagsError,
    UnsortedTagsError,
    create_compatible_tags_selector,
    parse_tag,
)
from packaging.utils import (
    InvalidName,
    InvalidSdistFilename,
    InvalidWheelFilename,
    canonicalize_name,
    canonicalize_version,
    parse_sdist_filename,
    parse_wheel_filename,
)
from packaging.version import InvalidVersion, Version, parse

if Path(packaging.__file__).resolve() != SRC / "packaging" / "__init__.py":
    raise ImportError("测试必须使用本项目的 src/packaging")


class TestVersion(unittest.TestCase):
    def test_parse_and_normalize(self):
        version = parse("v1.02RC1+Build_01")
        self.assertEqual(str(version), "1.2rc1+build.1")
        self.assertEqual(version.release, (1, 2))
        self.assertEqual(version.pre, ("rc", 1))
        self.assertTrue(version.is_prerelease)

    def test_numeric_comparison(self):
        self.assertGreater(Version("1.10"), Version("1.9"))
        self.assertEqual(Version("1.0.0"), Version("1"))

    def test_release_order(self):
        versions = ["1.0.post1", "1.0", "1.0.dev1", "1.0rc1"]
        self.assertEqual(
            sorted(versions, key=Version),
            ["1.0.dev1", "1.0rc1", "1.0", "1.0.post1"],
        )

    def test_empty_version_is_invalid(self):
        with self.assertRaises(InvalidVersion):
            Version("")

    def test_none_version_is_invalid(self):
        with self.assertRaises(InvalidVersion):
            Version(None)

    def test_parse_rejects_malformed_versions(self):
        for text in ("1..2", "1.0+", "latest"):
            with self.subTest(text=text), self.assertRaises(InvalidVersion):
                parse(text)

    def test_canonicalize_version_preserves_invalid_input(self):
        self.assertEqual(canonicalize_version("1..2"), "1..2")

    def test_zero_release_defaults(self):
        version = Version("0")
        self.assertEqual((version.major, version.minor, version.micro), (0, 0, 0))
        self.assertIsNone(version.pre)
        self.assertIsNone(version.local)
        self.assertEqual(version, Version("0.0.0"))

    def test_large_release_numbers_keep_unit_precision(self):
        large = 10**100
        version = Version(f"1.{large}")
        self.assertEqual(version.release, (1, large))
        self.assertLess(version, Version(f"1.{large + 1}"))


class TestSpecifiers(unittest.TestCase):
    def test_compatible_release(self):
        spec = Specifier("~=1.4.5")
        self.assertNotIn("1.4.4", spec)
        self.assertIn("1.4.9", spec)
        self.assertNotIn("1.5", spec)

    def test_bounds_and_exclusion(self):
        spec = SpecifierSet(">=1.2,<2,!=1.5")
        self.assertIn(Version("1.2"), spec)
        self.assertNotIn("1.5", spec)
        self.assertNotIn("2.0", spec)

    def test_filter_keeps_original_records(self):
        records = [
            {"version": "1.1", "format": "wheel"},
            {"version": "1.4", "format": "sdist"},
            {"version": "2.0", "format": "wheel"},
        ]
        spec = SpecifierSet(">=1.2,<2")
        matches = spec.filter(records, key=itemgetter("version"))
        self.assertEqual(list(matches), [records[1]])

    def test_prereleases_with_matching_final(self):
        spec = SpecifierSet(">=1.2,<2")
        candidates = ["1.4", "1.5rc1"]
        self.assertEqual(list(spec.filter(candidates)), ["1.4"])
        self.assertEqual(list(spec.filter(candidates, prereleases=True)), candidates)

    def test_prereleases_without_matching_final(self):
        spec = SpecifierSet(">=1.2,<2")
        candidates = ["1.5rc1", "2.0"]
        self.assertEqual(list(spec.filter(candidates)), ["1.5rc1"])
        self.assertEqual(list(spec.filter(candidates, prereleases=False)), [])

    def test_empty_and_conflicting_constraints(self):
        versions = ["1.0", "2.0"]
        self.assertEqual(list(SpecifierSet("").filter(versions)), versions)
        conflict = SpecifierSet(">=2") & SpecifierSet("<1")
        self.assertTrue(conflict.is_unsatisfiable())
        self.assertEqual(list(conflict.filter(versions)), [])

    def test_filter_empty_candidates(self):
        for spec in ("", ">=1.2,<2"):
            with self.subTest(spec=spec):
                self.assertEqual(list(SpecifierSet(spec).filter([])), [])

    def test_none_uses_configured_prerelease_policy(self):
        spec = SpecifierSet(">=1", prereleases=False)
        self.assertFalse(spec.contains("1.1rc1", prereleases=None))
        self.assertTrue(spec.contains("1.1rc1", prereleases=True))

    def test_lowest_possible_version(self):
        self.assertTrue(SpecifierSet("<0.dev0").is_unsatisfiable())
        self.assertIn("0.dev0", SpecifierSet("<=0.dev0"))

    def test_exclusive_upper_bound_excludes_its_own_prereleases(self):
        spec = SpecifierSet("<2", prereleases=True)
        self.assertIn("1.9rc1", spec)
        self.assertNotIn("2.0rc1", spec)

    def test_invalid_specifier_syntax(self):
        for text in ("=>1.0", "~=1", ">=1.*"):
            with self.subTest(text=text), self.assertRaises(InvalidSpecifier):
                Specifier(text)

    def test_one_invalid_clause_rejects_entire_set(self):
        with self.assertRaises(InvalidSpecifier):
            SpecifierSet(">=1.0,!=2.0,<")

    def test_invalid_candidates_do_not_match(self):
        spec = SpecifierSet(">=1,<2")
        self.assertFalse(spec.contains("1..2"))
        self.assertEqual(list(spec.filter(["1..2", "1.5", "latest"])), ["1.5"])


class TestRequirements(unittest.TestCase):
    def test_parse_dependency(self):
        req = Requirement('demo[fast]>=1.2,<2; python_version >= "3.10"')
        self.assertEqual(req.name, "demo")
        self.assertEqual(req.extras, {"fast"})
        self.assertEqual(req.specifier, SpecifierSet(">=1.2,<2"))
        self.assertEqual(req.marker, Marker('python_version >= "3.10"'))
        self.assertIsNone(req.url)

    def test_marker_uses_target_environment(self):
        marker = Marker('python_version >= "3.10" and sys_platform == "win32"')
        target = {"python_version": "3.11", "sys_platform": "win32"}
        self.assertTrue(marker.evaluate(target))
        self.assertFalse(marker.evaluate({**target, "python_version": "3.9"}))
        self.assertFalse(marker.evaluate({**target, "sys_platform": "linux"}))

    def test_missing_comma_between_extras(self):
        with self.assertRaises(InvalidRequirement):
            Requirement("demo[fast slow]>=1")

    def test_blank_requirement_is_invalid(self):
        for text in ("", " \t "):
            with self.subTest(text=text), self.assertRaises(InvalidRequirement):
                Requirement(text)

    def test_requirement_locates_unquoted_marker_value(self):
        text = "demo; python_version >= 3.11"
        with self.assertRaises(InvalidRequirement) as caught:
            Requirement(text)
        error = caught.exception
        self.assertEqual(error.source, text)
        self.assertIsNotNone(error.span)
        self.assertEqual(error.span[0], text.index("3.11"))

    def test_marker_rejects_single_equals(self):
        with self.assertRaises(InvalidMarker):
            Marker('python_version = "3.11"')

    def test_missing_marker_environment_key(self):
        marker = Marker('sys_platform == "linux"')
        with self.assertRaises(UndefinedEnvironmentName) as caught:
            marker.evaluate_prepared({})
        self.assertEqual(caught.exception.args, ("sys_platform",))

    def test_marker_rejects_string_in_place_of_extras_set(self):
        marker = Marker('"fast" in extras')
        with self.assertRaises(UndefinedComparison):
            marker.evaluate_prepared({"extras": "fast"})

    def test_name_only_requirement(self):
        req = Requirement("demo")
        self.assertEqual(req.extras, set())
        self.assertEqual(len(req.specifier), 0)
        self.assertIsNone(req.marker)
        self.assertIsNone(req.url)

    def test_none_extra_matches_empty_string(self):
        marker = Marker('extra == ""')
        self.assertTrue(marker.evaluate({"extra": None}))
        self.assertFalse(marker.evaluate({"extra": "fast"}))

    def test_metadata_converts_dependency_fields(self):
        metadata = Metadata.from_email(
            "Metadata-Version: 2.1\n"
            "Name: demo\n"
            "Version: 1.0\n"
            "Requires-Python: >=3.10\n"
            "Requires-Dist: data-kit>=1.8,<2\n\n"
        )
        self.assertEqual(metadata.version, Version("1.0"))
        self.assertEqual(metadata.requires_python, SpecifierSet(">=3.10"))
        self.assertEqual(metadata.requires_dist, [Requirement("data-kit>=1.8,<2")])

    def test_metadata_reports_all_invalid_fields(self):
        with self.assertRaises(ExceptionGroup) as caught:
            Metadata.from_raw(
                {"metadata_version": "2.1", "name": "demo!", "version": "1..2"}
            )
        errors = caught.exception.exceptions
        for error in errors:
            self.assertIsInstance(error, InvalidMetadata)
        self.assertCountEqual([error.field for error in errors], ["name", "version"])


class TestDistributions(unittest.TestCase):
    def test_normalize_name(self):
        self.assertEqual(canonicalize_name("Demo._-Pkg", validate=True), "demo-pkg")

    def test_invalid_name(self):
        with self.assertRaises(InvalidName):
            canonicalize_name("demo!pkg", validate=True)

    def test_empty_tag_components_are_invalid(self):
        for tag in ("", "-none-any", "py3--any", "py3-none-", "py2..py3-none-any"):
            with self.subTest(tag=tag), self.assertRaises(InvalidTag):
                parse_tag(tag)

    def test_unsorted_compressed_tags_fail_order_check(self):
        with self.assertRaises(UnsortedTagsError):
            parse_tag("py3.py2-none-any", validate_order=True)

    def test_compressed_tag_expansion_limit(self):
        tag = "py2.py3-none-any"
        expected = {Tag("py2", "none", "any"), Tag("py3", "none", "any")}
        self.assertEqual(parse_tag(tag, limit=None), expected)
        self.assertEqual(parse_tag(tag, limit=2), expected)
        with self.assertRaises(TooManyTagsError):
            parse_tag(tag, limit=1)

    def test_sdist_filename(self):
        self.assertEqual(
            parse_sdist_filename("data_kit-1.10.tar.gz"),
            ("data-kit", Version("1.10")),
        )

    def test_invalid_sdist_filenames(self):
        for filename in ("demo-1.0.tar", "demo.zip", "demo-latest.tar.gz"):
            with self.subTest(filename=filename):
                with self.assertRaises(InvalidSdistFilename):
                    parse_sdist_filename(filename)

    def test_invalid_wheel_filenames(self):
        for filename in (
            "demo-1.0.whl",
            "demo-latest-py3-none-any.whl",
            "demo-1.0-build-py3-none-any.whl",
            "demo-1.0-py3--any.whl",
        ):
            with self.subTest(filename=filename):
                with self.assertRaises(InvalidWheelFilename):
                    parse_wheel_filename(filename)

    def test_wheel_filename(self):
        name, version, build, tags = parse_wheel_filename(
            "data_kit-1.10-2-py3-none-any.whl"
        )
        self.assertEqual(name, "data-kit")
        self.assertEqual(version, Version("1.10"))
        self.assertEqual(build, (2, ""))
        self.assertEqual(tags, {Tag("py3", "none", "any")})

    def test_wheel_compatibility_and_priority(self):
        select = create_compatible_tags_selector(
            [Tag("cp311", "cp311", "win_amd64"), Tag("py3", "none", "any")]
        )
        candidates = [
            ("universal", parse_tag("py3-none-any")),
            ("other-python", parse_tag("cp312-cp312-win_amd64")),
            ("native", parse_tag("cp311-cp311-win_amd64")),
        ]
        self.assertEqual(list(select(candidates)), ["native", "universal"])


def run_example(main):
    # 示例会把 src 插入搜索路径，每次运行都使用独立的路径副本。
    output = StringIO()
    with patch.object(sys, "path", sys.path.copy()), redirect_stdout(output):
        main()
    return output.getvalue()


class TestEx05Compose(unittest.TestCase):
    def test_csv_report_for_default_targets(self):
        rows = list(csv.reader(StringIO(run_example(ex05_compose.main))))
        self.assertEqual(
            rows,
            [
                ["Python", "平台", "符合版本要求", "适用依赖名"],
                ["3.9", "linux", "否", "跳过"],
                ["3.10", "linux", "是", "demo-core, tomli"],
                ["3.11", "linux", "是", "demo-core"],
                ["3.11", "win32", "是", "demo-core, colorama"],
            ],
        )

    def test_combined_marker_and_python_upper_bound(self):
        project = """
        [project]
        requires-python = ">=3.10,<3.12"
        dependencies = ["helper; python_version < '3.11' and sys_platform == 'win32'"]
        """
        targets = [
            ("3.10", "win32"),
            ("3.10", "linux"),
            ("3.11", "win32"),
            ("3.12", "win32"),
        ]
        with (
            patch.object(ex05_compose, "PYPROJECT", project),
            patch.object(ex05_compose, "TARGETS", targets),
        ):
            rows = list(csv.reader(StringIO(run_example(ex05_compose.main))))
        # 支持当前 Python 但无适用依赖时，最后一列应为空。
        self.assertEqual(
            rows[1:],
            [
                ["3.10", "win32", "是", "helper"],
                ["3.10", "linux", "是", ""],
                ["3.11", "win32", "是", ""],
                ["3.12", "win32", "否", "跳过"],
            ],
        )


class TestEx06Options(unittest.TestCase):
    def test_strip_trailing_zero_preserves_other_normalization(self):
        raw = "v1.4.0RC1"
        self.assertEqual(canonicalize_version(raw), "1.4rc1")
        preserved = canonicalize_version(raw, strip_trailing_zero=False)
        self.assertEqual(preserved, "1.4.0rc1")

    def test_installed_prerelease_still_respects_bounds(self):
        spec = SpecifierSet(">=1,<2", prereleases=False)
        self.assertFalse(spec.contains("1.4.0rc1"))
        self.assertTrue(spec.contains("1.4.0rc1", installed=True))
        self.assertFalse(spec.contains("0.9rc1", installed=True))
        self.assertFalse(spec.contains("2.1rc1", installed=True))

    def test_example_compares_version_options(self):
        output = run_example(ex06_options.main)
        self.assertIn("默认 -> 1.4rc1", output)
        self.assertIn("strip_trailing_zero=False -> 1.4.0rc1", output)
        self.assertIn("1.4.0rc1：默认 -> False，installed=True -> True", output)
        self.assertIn("2.1rc1：默认 -> False，installed=True -> False", output)

    def test_example_reports_both_tag_errors(self):
        output = run_example(ex06_options.main)
        self.assertIn("默认 -> ['py2-none-any', 'py3-none-any']", output)
        self.assertIn("validate_order=True -> UnsortedTagsError", output)
        self.assertIn("limit=1 -> TooManyTagsError", output)


class TestUnicodeMetadata(unittest.TestCase):
    def test_utf8_round_trip(self):
        cases = [
            ("中文摘要", "第一行\n第二行\n"),
            ("Café", "Crème brûlée\n"),
            ("Cafe\u0301", "e\u0301 与 é 的编码不同\n"),
            ("多语言文本示例", "你好，世界！Café ☕\n"),
        ]
        for summary, description in cases:
            with self.subTest(summary=summary):
                metadata = Metadata.from_raw(
                    {
                        "metadata_version": "2.1",
                        "name": "Text_Demo",
                        "version": "1.0",
                        "summary": summary,
                        "description": description,
                    }
                )
                data = metadata.as_rfc822().as_bytes()
                restored = Metadata.from_email(data)
                self.assertEqual(restored.summary, summary)
                self.assertEqual(restored.description, description)

    def test_valid_distribution_names(self):
        cases = [
            ("Text_Demo", "text-demo"),
            ("Demo.Tools", "demo-tools"),
            ("CLI--2", "cli-2"),
            ("A", "a"),
        ]
        for name, expected in cases:
            with self.subTest(name=name):
                self.assertEqual(canonicalize_name(name, validate=True), expected)

    def test_non_ascii_distribution_names_are_invalid(self):
        for name in ("中文_Demo", "Café", "Ｄemo", "demo-☕"):
            with self.subTest(name=name), self.assertRaises(InvalidName):
                canonicalize_name(name, validate=True)


if __name__ == "__main__":
    unittest.main()
