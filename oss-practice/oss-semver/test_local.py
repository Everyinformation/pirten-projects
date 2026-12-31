"""用 unittest 验证本仓库 semver 的基本用法和核心 API。"""

import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from itertools import combinations
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
with patch.object(sys, "path", [str(ROOT / "src"), str(ROOT), *sys.path]):
    from semver import Version
    from examples_local import ex05_compose, ex06_options


class TestVersionParsing(unittest.TestCase):
    def test_constructor_defaults(self):
        version = Version(2)
        self.assertEqual(version.to_tuple(), (2, 0, 0, None, None))
        self.assertEqual(str(version), "2.0.0")

    def test_parse_and_format(self):
        text = "1.2.3-rc.1+build.4"
        version = Version.parse(text)
        self.assertEqual((version.major, version.minor, version.patch), (1, 2, 3))
        self.assertEqual(version.prerelease, "rc.1")
        self.assertEqual(version.build, "build.4")
        self.assertEqual(str(version), text)

    def test_to_dict(self):
        self.assertEqual(
            Version.parse("1.2.3").to_dict(),
            {"major": 1, "minor": 2, "patch": 3, "prerelease": None, "build": None},
        )

    def test_optional_minor_and_patch(self):
        with self.assertRaises(ValueError):
            Version.parse("2.4")
        for text, expected in [("2", "2.0.0"), ("2.4", "2.4.0")]:
            with self.subTest(text=text):
                version = Version.parse(text, optional_minor_and_patch=True)
                self.assertEqual(str(version), expected)

    def test_is_valid(self):
        self.assertTrue(Version.is_valid("1.2.3-rc.1+build.01"))
        self.assertFalse(Version.is_valid("1.2.3-rc.01"))


class TestVersionBoundaries(unittest.TestCase):
    def test_empty_input(self):
        for value in ("", b""):
            with self.subTest(value=value):
                self.assertFalse(Version.is_valid(value))
                with self.assertRaises(ValueError):
                    Version.parse(value)

    def test_none_input(self):
        with self.assertRaises(TypeError):
            Version.parse(None)
        with self.assertRaises(TypeError):
            Version.is_valid(None)

    def test_invalid_characters(self):
        for text in ("1.2.3\n", "1.2.3-rc_1", "1.2.3+build..1", "１.2.3"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    Version.parse(text)

    def test_zero_version(self):
        version = Version.parse("0.0.0")
        self.assertEqual(version.to_tuple(), (0, 0, 0, None, None))
        self.assertEqual(str(version.bump_patch()), "0.0.1")

    def test_negative_parts(self):
        for parts in [(-1, 0, 0), (0, -1, 0), (0, 0, -1)]:
            with self.subTest(parts=parts):
                with self.assertRaises(ValueError):
                    Version(*parts)

    def test_length_limit(self):
        prefix = "1.2.3+"
        text = prefix + "a" * (Version.MAX_LENGTH - len(prefix))
        self.assertEqual(str(Version.parse(text)), text)
        with self.assertRaises(ValueError):
            Version.parse(text + "a")

    def test_large_patch_carry(self):
        # 修订号全为 9，递增时需要多一位，恰好超出版本号长度上限。
        prefix = "0.0."
        digits = Version.MAX_LENGTH - len(prefix)
        version = Version.parse(prefix + "9" * digits)
        self.assertEqual(version.patch, 10**digits - 1)
        with self.assertRaises(ValueError):
            version.bump_patch()

    def test_empty_match_expression(self):
        with self.assertRaises(ValueError):
            Version(1, 2, 3).match("")


class TestVersionErrors(unittest.TestCase):
    def setUp(self):
        self.version = Version(1, 2, 3)

    def test_malformed_versions(self):
        for text in ("01.2.3", "1.2.x", "1.2.3.4", "1.2.3-", "1.2.3+"):
            with self.subTest(text=text):
                self.assertFalse(Version.is_valid(text))
                with self.assertRaises(ValueError):
                    Version.parse(text)

    def test_invalid_match_expression(self):
        for expr in ("~=1.2.3", ">=1.2", "<=bad", ">="):
            with self.subTest(expr=expr):
                with self.assertRaises(ValueError):
                    self.version.match(expr)

    def test_compare_invalid_operands(self):
        with self.assertRaises(TypeError):
            self.version.compare(123)
        with self.assertRaises(ValueError):
            self.version.compare("1.2.x")

    def test_is_compatible_requires_version(self):
        with self.assertRaises(TypeError):
            self.version.is_compatible("1.3.0")

    def test_next_version_rejects_unsupported_part(self):
        with self.assertRaises(ValueError):
            self.version.next_version("build")

    def test_replace_unknown_field(self):
        with self.assertRaisesRegex(TypeError, "revision"):
            self.version.replace(revision=4)

    def test_invalid_bump_tokens(self):
        with self.assertRaises(ValueError):
            self.version.bump_prerelease(token="rc.01")
        with self.assertRaises(ValueError):
            self.version.bump_build(token="build_name")

    def test_invalid_or_undefined_index(self):
        for index in (-1, 3, 4, 5):
            with self.subTest(index=index):
                with self.assertRaises(IndexError):
                    _ = self.version[index]

    def test_read_only_attribute(self):
        with self.assertRaises(AttributeError):
            self.version.patch = 4
        self.assertEqual(self.version.patch, 3)


class TestVersionComparison(unittest.TestCase):
    def test_compare(self):
        version = Version.parse("1.10.0")
        self.assertEqual(version.compare("1.9.0"), 1)
        self.assertEqual(version.compare("1.10.0"), 0)
        self.assertEqual(version.compare("2.0.0"), -1)

    def test_prerelease_order(self):
        self.assertLess(Version.parse("1.0.0-rc.2"), Version.parse("1.0.0-rc.10"))
        self.assertLess(Version.parse("1.0.0-rc.10"), Version.parse("1.0.0"))

    def test_semver_precedence_pairs(self):
        # 按 SemVer 规范中的优先级从低到高排列，逐对检查正反两个方向。
        ordered = [
            "1.0.0-alpha",
            "1.0.0-alpha.1",
            "1.0.0-alpha.beta",
            "1.0.0-beta",
            "1.0.0-beta.2",
            "1.0.0-beta.11",
            "1.0.0-rc.1",
            "1.0.0",
        ]
        for lower, higher in combinations(ordered, 2):
            with self.subTest(lower=lower, higher=higher):
                left = Version.parse(lower)
                right = Version.parse(higher)
                self.assertLess(left, right)
                self.assertEqual(left.compare(right), -1)
                self.assertEqual(right.compare(left), 1)

    def test_build_does_not_affect_precedence(self):
        self.assertEqual(Version.parse("1.2.3+build.1"), Version.parse("1.2.3+build.2"))

    def test_match(self):
        version = Version.parse("1.2.3")
        for expr, expected in [
            (">=1.2.3", True),
            (">1.2.3", False),
            ("<2.0.0", True),
            ("<=1.2.2", False),
            ("==1.2.3", True),
            ("!=1.2.3", False),
            ("1.2.3", True),
        ]:
            with self.subTest(expr=expr):
                self.assertEqual(version.match(expr), expected)

    def test_is_compatible(self):
        current = Version(1, 2, 3)
        self.assertTrue(current.is_compatible(Version(1, 3, 0)))
        self.assertFalse(current.is_compatible(Version(1, 1, 0)))
        self.assertFalse(current.is_compatible(Version(2, 0, 0)))


class TestVersionUpdates(unittest.TestCase):
    def test_bump_numeric_parts(self):
        version = Version.parse("1.2.3-rc.1+build.4")
        self.assertEqual(str(version.bump_major()), "2.0.0")
        self.assertEqual(str(version.bump_minor()), "1.3.0")
        self.assertEqual(str(version.bump_patch()), "1.2.4")
        self.assertEqual(str(version), "1.2.3-rc.1+build.4")

    def test_bump_prerelease(self):
        first = Version(1, 2, 3).bump_prerelease()
        self.assertEqual(str(first), "1.2.3-rc.1")
        self.assertEqual(str(first.bump_prerelease()), "1.2.3-rc.2")

    def test_bump_build(self):
        version = Version.parse("1.2.3-rc.1+build.4")
        self.assertEqual(str(version.bump_build()), "1.2.3-rc.1+build.5")

    def test_next_version(self):
        beta = Version(2, 4, 0).next_version("prerelease", prerelease_token="beta")
        self.assertEqual(str(beta), "2.4.1-beta.1")
        self.assertEqual(str(beta.next_version("patch")), "2.4.1")

    def test_replace(self):
        version = Version.parse("1.2.3-rc.1")
        updated = version.replace(patch=4, prerelease=None)
        self.assertEqual(str(updated), "1.2.4")
        self.assertEqual(str(version), "1.2.3-rc.1")

    def test_finalize_version(self):
        version = Version.parse("1.2.3-rc.1+build.4")
        self.assertEqual(str(version.finalize_version()), "1.2.3")


def example_output(main):
    with redirect_stdout(StringIO()) as output:
        main()
    return output.getvalue().splitlines()


class TestEx05Compose(unittest.TestCase):
    def test_dependency_report(self):
        *rows, summary = example_output(ex05_compose.main)
        statuses = [(row.split()[0], row.split()[-1]) for row in rows]
        self.assertEqual(
            statuses,
            [
                ("parser", "需要升级"),
                ("renderer", "需要升级"),
                ("storage", "符合要求"),
                ("logger", "符合要求"),
            ],
        )
        self.assertEqual(summary, "需要升级的依赖共 2 个 parser renderer")

    def test_exact_minimum_needs_no_upgrade(self):
        csv_text = "name,installed,minimum\nclient,1.2.3,1.2.3\n"
        with patch.object(ex05_compose, "DEPENDENCIES", csv_text):
            row, summary = example_output(ex05_compose.main)
        self.assertTrue(row.endswith("符合要求"))
        self.assertEqual(summary, "需要升级的依赖共 0 个")

    def test_invalid_csv_version(self):
        csv_text = "name,installed,minimum\nclient,1.2.x,1.2.3\n"
        with patch.object(ex05_compose, "DEPENDENCIES", csv_text):
            with self.assertRaises(ValueError):
                example_output(ex05_compose.main)


class TestEx06Options(unittest.TestCase):
    def setUp(self):
        self.lines = example_output(ex06_options.main)

    def test_bump_when_empty_changes_precedence(self):
        self.assertIn("默认设置 1.2.3-rc.1 > 1.2.3 为 False", self.lines)
        self.assertIn("bump_when_empty=True 1.2.4-rc.1 > 1.2.3 为 True", self.lines)

    def test_prerelease_tokens(self):
        for token, expected in [
            (None, "1.2.4-rc.1"),
            ("", "1.2.4-1"),
            ("beta", "1.2.4-beta.1"),
        ]:
            with self.subTest(token=token):
                self.assertIn(f"token={token!r} -> {expected}", self.lines)

    def test_existing_prerelease_keeps_patch(self):
        self.assertIn(
            "再次设置 bump_when_empty=True 1.2.4-rc.1 -> 1.2.4-rc.2", self.lines
        )


if __name__ == "__main__":
    unittest.main()
