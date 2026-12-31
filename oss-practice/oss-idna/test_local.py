"""使用本地 idna 包测试域名转换、兼容映射与标签校验。"""

import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import idna
from examples_local import ex05_compose, ex06_options

if Path(idna.__file__).resolve() != ROOT / "idna" / "__init__.py":
    raise ImportError("测试必须使用当前项目的 idna 包")


class TestDomainConversion(unittest.TestCase):
    def test_ascii_domain(self):
        self.assertEqual(idna.encode("example.test"), b"example.test")
        self.assertEqual(idna.decode(b"example.test"), "example.test")

    def test_unicode_round_trip(self):
        encoded = idna.encode("例子.测试")
        self.assertIsInstance(encoded, bytes)
        self.assertEqual(encoded, b"xn--fsqu00a.xn--0zwm56d")
        self.assertEqual(idna.decode(encoded), "例子.测试")

    def test_trailing_dot_preserved(self):
        self.assertEqual(idna.encode("例子.test."), b"xn--fsqu00a.test.")
        self.assertEqual(idna.decode("xn--fsqu00a.test."), "例子.test.")

    def test_strict_separator(self):
        self.assertEqual(idna.encode("example。test"), b"example.test")
        with self.assertRaises(idna.InvalidCodepoint):
            idna.encode("example。test", strict=True)

    def test_display_preserves_invalid_alabel(self):
        domain = "xn--.xn--fsqu00a"
        with self.assertRaises(idna.IDNAError) as caught:
            idna.decode(domain)
        self.assertEqual(caught.exception.code, "invalid_alabel")
        self.assertEqual(idna.decode(domain, display=True), "xn--.例子")

    def test_empty_domain(self):
        with self.assertRaises(idna.IDNAError) as caught:
            idna.encode("")
        self.assertEqual(caught.exception.code, "empty_domain")

    def test_empty_label(self):
        with self.assertRaises(idna.IDNAError) as caught:
            idna.encode("a..test")
        self.assertEqual(caught.exception.code, "empty_label")


class TestUTS46(unittest.TestCase):
    def test_remap_width_case_and_separator(self):
        self.assertEqual(idna.uts46_remap("ＥＸＡＭＰＬＥ。测试"), "example.测试")

    def test_encoding_with_mapping(self):
        domain = "ＳＨＯＰ.测试"
        with self.assertRaises(idna.InvalidCodepoint):
            idna.encode(domain)
        self.assertEqual(idna.encode(domain, uts46=True, std3_rules=True), b"shop.xn--0zwm56d")

    def test_std3_rules(self):
        self.assertEqual(idna.uts46_remap("a_b.test", std3_rules=False), "a_b.test")
        with self.assertRaises(idna.InvalidCodepoint) as caught:
            idna.uts46_remap("a_b.test", std3_rules=True)
        self.assertEqual(caught.exception.code, "uts46_std3")


class TestLabel(unittest.TestCase):
    def test_single_label_conversion(self):
        self.assertEqual(idna.alabel("例子"), b"xn--fsqu00a")
        self.assertEqual(idna.ulabel(b"xn--fsqu00a"), "例子")

    def test_invalid_codepoint_details(self):
        with self.assertRaises(idna.InvalidCodepoint) as caught:
            idna.check_label("a_b")
        error = caught.exception
        self.assertEqual(error.code, "disallowed_codepoint")
        self.assertEqual(error.codepoint, ord("_"))
        self.assertEqual(error.position, 2)

    def test_nfc_required(self):
        self.assertIsNone(idna.check_label("café"))
        with self.assertRaises(idna.IDNAError) as caught:
            idna.check_label("cafe\u0301")
        self.assertEqual(caught.exception.code, "not_nfc")

    def test_label_length_limit(self):
        self.assertEqual(idna.alabel("a" * 63), b"a" * 63)
        with self.assertRaises(idna.IDNAError) as caught:
            idna.alabel("a" * 64)
        self.assertEqual(caught.exception.code, "label_too_long")


class TestBoundaryCases(unittest.TestCase):
    def test_empty_bytes(self):
        for convert in (idna.encode, idna.decode):
            for value in (b"", bytearray()):
                with self.subTest(api=convert.__name__, value=value):
                    with self.assertRaises(idna.IDNAError) as caught:
                        convert(value)
                    self.assertEqual(caught.exception.code, "empty_domain")

    def test_none_input(self):
        for convert in (idna.encode, idna.decode):
            with self.subTest(api=convert.__name__):
                with self.assertRaises(idna.IDNAError) as caught:
                    convert(None)
                self.assertEqual(caught.exception.code, "invalid_ascii")

    def test_non_ascii_bytes(self):
        for convert in (idna.encode, idna.decode):
            with self.subTest(api=convert.__name__):
                with self.assertRaises(idna.IDNAError) as caught:
                    convert(b"\xff.test")
                self.assertEqual(caught.exception.code, "invalid_ascii")

    def test_empty_labels_at_domain_edges(self):
        for domain in (".", ".test", "example.test.."):
            with self.subTest(domain=domain):
                with self.assertRaises(idna.IDNAError) as caught:
                    idna.decode(domain)
                self.assertEqual(caught.exception.code, "empty_label")

    def test_unicode_label_encoded_length(self):
        # 63 字节的限制包含 xn-- 前缀和 Punycode 编码结果。
        self.assertEqual(len(idna.alabel("é" * 57)), 63)
        with self.assertRaises(idna.IDNAError) as caught:
            idna.alabel("é" * 58)
        self.assertEqual(caught.exception.code, "label_too_long")

    def test_domain_length_limit(self):
        # 3 个 63 字节标签、3 个点和 1 个 61 字节标签共 253 字节。
        domain = ("a" * 63 + ".") * 3 + "b" * 61
        for suffix in ("", "."):
            with self.subTest(trailing_dot=bool(suffix)):
                name = domain + suffix
                self.assertEqual(idna.encode(name), name.encode("ascii"))
                with self.assertRaises(idna.IDNAError) as caught:
                    idna.encode(domain + "b" + suffix)
                self.assertEqual(caught.exception.code, "domain_too_long")

    def test_remap_input_limit(self):
        self.assertEqual(idna.uts46_remap("A" * 1024), "a" * 1024)
        with self.assertRaises(idna.IDNAError) as caught:
            idna.uts46_remap("A" * 1025)
        self.assertEqual(caught.exception.code, "input_too_long")


class TestErrorPaths(unittest.TestCase):
    def test_misplaced_hyphens(self):
        for label, code in (
            ("-abc", "hyphen_start_end"),
            ("abc-", "hyphen_start_end"),
            ("ab--cd", "hyphen_3_4"),
        ):
            with self.subTest(label=label):
                with self.assertRaises(idna.IDNAError) as caught:
                    idna.encode(label + ".test")
                self.assertEqual(caught.exception.code, code)

    def test_leading_combining_mark(self):
        with self.assertRaises(idna.IDNAError) as caught:
            idna.alabel("\u0301abc")
        self.assertEqual(caught.exception.code, "leading_combiner")
        self.assertEqual(caught.exception.position, 1)

    def test_invalid_utf8_label(self):
        with self.assertRaises(idna.IDNAError) as caught:
            idna.check_label(b"a\xff")
        self.assertEqual(caught.exception.code, "invalid_utf8")

    def test_invalid_joiner_context(self):
        label = "a\u200db"
        self.assertFalse(idna.valid_contextj(label, 1))
        with self.assertRaises(idna.InvalidCodepointContext) as caught:
            idna.check_label(label)
        self.assertEqual(caught.exception.code, "contextj")
        self.assertEqual(caught.exception.position, 2)

    def test_invalid_middle_dot_context(self):
        # 中点只允许出现在两个小写字母 l 之间。
        label = "a·b"
        self.assertFalse(idna.valid_contexto(label, 1))
        with self.assertRaises(idna.InvalidCodepointContext) as caught:
            idna.encode(label + ".test")
        self.assertEqual(caught.exception.code, "contexto")
        self.assertEqual(caught.exception.codepoint, ord("·"))

    def test_mixed_text_directions(self):
        # 从左到右的标签中混入希伯来字母。
        with self.assertRaises(idna.IDNABidiError) as caught:
            idna.encode("a\u05d0.test")
        self.assertEqual(caught.exception.code, "bidi_rule_5")
        self.assertEqual(caught.exception.position, 2)

    def test_invalid_alabels(self):
        for label, code in (
            (b"xn--abc-", "invalid_alabel"),
            (b"xn---bbk", "non_canonical_alabel"),
        ):
            with self.subTest(label=label):
                with self.assertRaises(idna.IDNAError) as caught:
                    idna.ulabel(label)
                self.assertEqual(caught.exception.code, code)

    def test_uts46_disallowed_character(self):
        domain = "a\ufffd.test"
        with self.assertRaises(idna.InvalidCodepoint) as caught:
            idna.uts46_remap(domain)
        self.assertEqual(caught.exception.code, "uts46_disallowed")
        self.assertEqual(caught.exception.text, domain)
        self.assertEqual(caught.exception.position, 2)


class TestExampleComposition(unittest.TestCase):
    def test_ex05_only_hostname_changes(self):
        with redirect_stdout(StringIO()) as output:
            ex05_compose.main()

        source, host, result = output.getvalue().splitlines()
        original = urlsplit(source.removeprefix("原始网址 "))
        rebuilt = urlsplit(result.removeprefix("重组网址 "))
        self.assertEqual(host, "ASCII 主机名 xn--fsqu00a.test")
        self.assertEqual(rebuilt.hostname, "xn--fsqu00a.test")
        self.assertEqual(idna.decode(rebuilt.hostname), original.hostname)
        self.assertEqual(rebuilt.port, 8443)
        self.assertEqual(rebuilt.scheme, original.scheme)
        self.assertEqual(rebuilt.path, original.path)
        self.assertEqual(rebuilt.query, original.query)
        self.assertEqual(rebuilt.fragment, original.fragment)


class TestExampleOptions(unittest.TestCase):
    def test_ex06_encoding_and_display(self):
        with redirect_stdout(StringIO()) as output:
            ex06_options.main()

        lines = output.getvalue().splitlines()
        self.assertIn("默认编码 b'xn--fsqu00a.test'", lines)
        self.assertIn("strict=True 编码失败 disallowed_codepoint", lines)
        self.assertIn("strict=True, uts46=True b'xn--fsqu00a.test'", lines)
        self.assertIn("默认解码失败 invalid_alabel", lines)
        self.assertIn("display=True xn--.例子.test", lines)

    def test_uts46_maps_separators_before_strict_split(self):
        for separator in ("。", "．", "｡"):
            with self.subTest(separator=separator):
                domain = f"例子{separator}test"
                with self.assertRaises(idna.InvalidCodepoint) as caught:
                    idna.encode(domain, strict=True)
                self.assertEqual(caught.exception.codepoint, ord(separator))
                self.assertEqual(idna.encode(domain, strict=True, uts46=True), b"xn--fsqu00a.test")

    def test_display_still_rejects_invalid_plain_label(self):
        with self.assertRaises(idna.InvalidCodepoint) as caught:
            idna.decode("XN--.bad_name.test", display=True)
        self.assertEqual(caught.exception.text, "bad_name")
        self.assertEqual(caught.exception.codepoint, ord("_"))


class TestUnicodeDomains(unittest.TestCase):
    def test_known_domain_pairs(self):
        for domain, ascii_name in (
            ("例子.测试.", b"xn--fsqu00a.xn--0zwm56d."),
            ("chá.茶.test", b"xn--ch-nia.xn--cl1a.test"),
            ("bücher.test", b"xn--bcher-kva.test"),
            ("ドメイン.テスト", b"xn--eckwd4c7c.xn--zckzah"),
        ):
            with self.subTest(domain=domain):
                self.assertEqual(idna.encode(domain), ascii_name)
                self.assertEqual(idna.decode(ascii_name), domain)

    def test_decomposed_pinyin(self):
        # 默认编码要求 NFC，启用 UTS #46 后会先组合声调。
        for decomposed, composed in (
            ("ma\u0304.妈.test", "mā.妈.test"),
            ("cha\u0301.茶.test", "chá.茶.test"),
            ("ma\u030c.马.test", "mǎ.马.test"),
            ("lu\u0308\u0300.绿.test", "lǜ.绿.test"),
        ):
            with self.subTest(domain=decomposed):
                with self.assertRaises(idna.IDNAError) as caught:
                    idna.encode(decomposed)
                self.assertEqual(caught.exception.code, "not_nfc")
                self.assertEqual(idna.uts46_remap(decomposed), composed)
                self.assertEqual(idna.encode(decomposed, uts46=True), idna.encode(composed))

    def test_uts46_mapping_round_trip(self):
        for domain, expected in (
            ("ＣＡＦＥ。茶.test", "cafe.茶.test"),
            ("例子．ＴＥＳＴ｡", "例子.test."),
            ("co\u00adop.test", "coop.test"),  # 忽略软连字符
            ("Faß.TEST", "faß.test"),  # 保留 ß
        ):
            with self.subTest(domain=domain):
                self.assertEqual(idna.uts46_remap(domain), expected)
                encoded = idna.encode(domain, uts46=True, std3_rules=True)
                self.assertEqual(idna.decode(encoded), expected)


if __name__ == "__main__":
    unittest.main()
