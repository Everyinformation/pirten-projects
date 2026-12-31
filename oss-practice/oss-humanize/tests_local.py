"""用 PYTHONPATH=src python3 -B tests_local.py 运行本地测试。"""

from __future__ import annotations

import datetime as dt
import unittest

try:
    import humanize
except ModuleNotFoundError as exc:
    if exc.name != "humanize._version":
        raise
    # 未构建的源码缺少版本模块，仅在本进程中补充它。
    import sys
    from types import ModuleType

    version = ModuleType("humanize._version")
    version.__version__ = "0+local"
    sys.modules[version.__name__] = version
    import humanize


class TestHumanize(unittest.TestCase):
    def test_intcomma_grouping(self):
        self.assertEqual(humanize.intcomma(999), "999")
        self.assertEqual(humanize.intcomma(1_234_567), "1,234,567")
        self.assertEqual(humanize.intcomma(-12_345), "-12,345")

    def test_intcomma_ndigits(self):
        self.assertEqual(humanize.intcomma(12_345.678, ndigits=2), "12,345.68")
        self.assertEqual(humanize.intcomma(12_345.6, ndigits=2), "12,345.60")

    def test_intword_units(self):
        self.assertEqual(humanize.intword(999), "999")
        self.assertEqual(humanize.intword(1_000), "1.0 thousand")
        self.assertEqual(humanize.intword(1_234_567), "1.2 million")
        self.assertEqual(humanize.intword(1_000_000_000), "1.0 billion")

    def test_intword_rounding(self):
        self.assertEqual(humanize.intword(1_234_567, format="%.3f"), "1.235 million")
        self.assertEqual(humanize.intword(-999_999), "-1.0 million")

    def test_ordinal_suffixes(self):
        for value, expected in ((21, "21st"), (22, "22nd"), (23, "23rd"), (24, "24th")):
            with self.subTest(value=value):
                self.assertEqual(humanize.ordinal(value), expected)

    def test_ordinal_exceptions(self):
        for value in (11, 12, 13, 111, 112, 113):
            with self.subTest(value=value):
                self.assertEqual(humanize.ordinal(value), f"{value}th")

    def test_naturalsize_decimal(self):
        self.assertEqual(humanize.naturalsize(1), "1 Byte")
        self.assertEqual(humanize.naturalsize(999), "999 Bytes")
        self.assertEqual(humanize.naturalsize(1000), "1.0 kB")
        self.assertEqual(humanize.naturalsize(1_000_000), "1.0 MB")

    def test_naturalsize_binary(self):
        self.assertEqual(humanize.naturalsize(1023, binary=True), "1023 Bytes")
        self.assertEqual(humanize.naturalsize(1024, binary=True), "1.0 KiB")
        self.assertEqual(humanize.naturalsize(1_000_000, binary=True), "976.6 KiB")

    def test_natural_list_empty(self):
        self.assertEqual(humanize.natural_list([]), "")

    def test_fractional_integers(self):
        for value in (-3, 0, 3):
            with self.subTest(value=value):
                self.assertEqual(humanize.fractional(value), str(value))

    def test_naturaldelta_zero(self):
        self.assertEqual(humanize.naturaldelta(0), "a moment")
        self.assertEqual(humanize.naturaldelta(dt.timedelta(0)), "a moment")

    def test_apnumber_boundaries(self):
        cases = ((-1, "-1"), (0, "zero"), (9, "nine"), (10, "10"))
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(humanize.apnumber(value), expected)


if __name__ == "__main__":
    unittest.main()
