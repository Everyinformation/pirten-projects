"""在仓库根目录运行 python3 -B -m unittest -v test_local。"""

import json
import runpy
import sys
import unittest
from contextlib import redirect_stdout
from importlib.metadata import PackageNotFoundError
from io import StringIO
from itertools import product
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit


def load_local_hpack():
    src = Path(__file__).resolve().parent / "src"
    sys.path.insert(0, str(src))
    try:
        import hpack
    except PackageNotFoundError:
        # 未构建的源码缺少版本信息，沿用本地示例的进程内开发版标记。
        sys.modules["hpack._version"] = SimpleNamespace(version="0.0.0-dev")
        import hpack
    finally:
        sys.path.pop(0)

    if Path(hpack.__file__).resolve() != src / "hpack" / "__init__.py":
        raise ImportError("未加载当前仓库的 hpack")
    return hpack


hpack = load_local_hpack()


class TestHpack(unittest.TestCase):
    def setUp(self):
        self.encoder = hpack.Encoder()
        self.decoder = hpack.Decoder()

    def test_text_round_trip_preserves_order_and_duplicates(self):
        headers = [
            (":method", "GET"),
            (":scheme", "https"),
            (":authority", "example.org"),
            (":path", "/"),
            ("x-tag", "图书"),
            ("x-tag", "文具"),
        ]
        block = self.encoder.encode(headers)
        self.assertIsInstance(block, bytes)
        self.assertEqual(self.decoder.decode(block), headers)

    def test_static_table_indexes(self):
        headers = [(":method", "GET"), (":scheme", "https"), (":path", "/")]
        # HPACK 静态表中的第 2、7、4 项。
        block = b"\x82\x87\x84"
        self.assertEqual(self.encoder.encode(headers), block)
        self.assertEqual(self.decoder.decode(block), headers)

    def test_raw_returns_bytes(self):
        headers = [(b":status", b"200"), (b"content-type", b"text/plain")]
        block = self.encoder.encode(headers)
        self.assertEqual(self.decoder.decode(block, raw=True), headers)

    def test_dictionary_puts_pseudo_headers_first(self):
        block = self.encoder.encode({"accept": "text/plain", ":method": "GET"})
        self.assertEqual(self.decoder.decode(block), [(":method", "GET"), ("accept", "text/plain")])

    def test_huffman_option(self):
        headers = [(":authority", "example.org")]
        # 使用两个全新的编码器，避免第二次编码直接引用动态表。
        plain = self.encoder.encode(headers, huffman=False)
        compressed = hpack.Encoder().encode(headers, huffman=True)
        self.assertIn(b"example.org", plain)
        self.assertLess(len(compressed), len(plain))
        self.assertEqual(self.decoder.decode(plain), headers)
        self.assertEqual(hpack.Decoder().decode(compressed), headers)

    def test_header_tuple_indexing_flags(self):
        headers = [
            hpack.HeaderTuple("x-first", "one"),
            hpack.NeverIndexedHeaderTuple("x-second", "two"),
        ]
        decoded = self.decoder.decode(self.encoder.encode(headers))
        self.assertEqual(decoded, headers)
        self.assertTrue(decoded[0].indexable)
        self.assertFalse(decoded[1].indexable)

    def test_sensitive_flag_returns_never_indexed_tuple(self):
        block = self.encoder.encode([("x-demo", "sample", True)])
        field, = self.decoder.decode(block)
        self.assertEqual(field, ("x-demo", "sample"))
        self.assertIsInstance(field, hpack.NeverIndexedHeaderTuple)

    def test_repeated_headers_reuse_dynamic_table(self):
        headers = [("x-category", "stationery")]
        first = self.encoder.encode(headers)
        second = self.encoder.encode(headers)
        self.assertLess(len(second), len(first))
        self.assertEqual(self.decoder.decode(first), headers)
        self.assertEqual(self.decoder.decode(second), headers)

    def test_table_size_update_reaches_decoder(self):
        self.encoder.header_table_size = 256
        headers = [(":status", "200")]
        self.assertEqual(self.decoder.decode(self.encoder.encode(headers)), headers)
        self.assertEqual(self.decoder.header_table_size, 256)

    def test_decoder_header_list_limit(self):
        headers = [("x", "y")]
        block = self.encoder.encode(headers)
        # HPACK 计入名称和值各 1 字节，以及每个字段固定的 32 字节。
        self.assertEqual(hpack.Decoder(max_header_list_size=34).decode(block), headers)
        with self.assertRaises(hpack.OversizedHeaderListError):
            hpack.Decoder(max_header_list_size=33).decode(block)


class TestHpackBoundaries(unittest.TestCase):
    def test_empty_headers_and_block(self):
        for headers in ([], {}, ()):
            with self.subTest(headers=headers):
                self.assertEqual(hpack.Encoder().encode(headers), b"")
        self.assertEqual(hpack.Decoder().decode(b""), [])

    def test_empty_value_preserves_field(self):
        headers = [("x-note", "")]
        block = hpack.Encoder().encode(headers)
        self.assertEqual(hpack.Decoder().decode(block), headers)

    def test_encode_rejects_none(self):
        with self.assertRaises(TypeError):
            hpack.Encoder().encode(None)

    def test_decode_rejects_none(self):
        with self.assertRaises(TypeError):
            hpack.Decoder().decode(None)

    def test_none_sensitive_flag_matches_default(self):
        default = hpack.Encoder().encode([("x-note", "sample")])
        explicit = hpack.Encoder().encode([("x-note", "sample", None)])
        self.assertEqual(explicit, default)

    def test_non_utf8_value_requires_raw_mode(self):
        headers = [(b"x-note", b"\xff")]
        block = hpack.Encoder().encode(headers)
        with self.assertRaises(hpack.HPACKDecodingError):
            hpack.Decoder().decode(block)
        self.assertEqual(hpack.Decoder().decode(block, raw=True), headers)

    def test_literal_length_prefix_boundary(self):
        # 关闭 Huffman 编码后，值长达到 127 时，7 位长度前缀需要续字节。
        for size, prefix in ((126, b"\x7e"), (127, b"\x7f\x00"), (128, b"\x7f\x01")):
            with self.subTest(size=size):
                value = b"a" * size
                headers = [(b":authority", value)]
                block = hpack.Encoder().encode(headers, huffman=False)
                self.assertEqual(block, b"\x41" + prefix + value)
                self.assertEqual(hpack.Decoder().decode(block, raw=True), headers)

    def test_zero_table_size_disables_dynamic_reuse(self):
        encoder = hpack.Encoder()
        decoder = hpack.Decoder()
        encoder.header_table_size = 0
        # 先单独发送容量更新，保证随后两个首部块可直接比较。
        self.assertEqual(decoder.decode(encoder.encode([])), [])
        self.assertEqual(decoder.header_table_size, 0)
        headers = [("x-note", "sample")]
        first = encoder.encode(headers)
        second = encoder.encode(headers)
        self.assertEqual(first, second)
        self.assertEqual(decoder.decode(first), headers)
        self.assertEqual(decoder.decode(second), headers)

    def test_zero_header_list_limit_accepts_only_empty_list(self):
        decoder = hpack.Decoder(max_header_list_size=0)
        self.assertEqual(decoder.decode(b""), [])
        with self.assertRaises(hpack.OversizedHeaderListError):
            decoder.decode(hpack.Encoder().encode([("x", "")]))

    def test_default_header_list_limit_and_one_byte_over(self):
        # 默认上限为 64 KiB，扣除 32 字节固定开销和 1 字节的字段名。
        value = b"a" * (65536 - 32 - 1)
        headers = [(b"x", value)]
        block = hpack.Encoder().encode(headers, huffman=False)
        self.assertEqual(hpack.Decoder().decode(block, raw=True), headers)
        oversized = hpack.Encoder().encode([(b"x", value + b"a")], huffman=False)
        with self.assertRaises(hpack.OversizedHeaderListError):
            hpack.Decoder().decode(oversized, raw=True)


class TestHpackErrors(unittest.TestCase):
    def test_encoder_rejects_integer_as_field(self):
        with self.assertRaises(TypeError):
            hpack.Encoder().encode([42])

    def test_encoder_rejects_unpaired_surrogate(self):
        # 单独的代理码位无法编码为 UTF-8。
        with self.assertRaises(UnicodeEncodeError):
            hpack.Encoder().encode([("x-note", "\ud800")])

    def test_decoder_rejects_text_instead_of_bytes(self):
        with self.assertRaises(TypeError):
            hpack.Decoder().decode("GET")

    def test_invalid_table_indexes(self):
        # 索引从 1 开始，静态表有 61 项，新解码器的动态表为空。
        for index in (0, 62):
            with self.subTest(index=index):
                with self.assertRaises(hpack.InvalidTableIndexError):
                    hpack.Decoder().decode(bytes([0x80 | index]))

    def test_incomplete_index_integer(self):
        # 索引的 7 位前缀全为 1，缺少后续字节。
        with self.assertRaisesRegex(hpack.HPACKDecodingError, "integer representation"):
            hpack.Decoder().decode(b"\xff")

    def test_truncated_literal_name_or_value(self):
        # 两种情况都声明长度为 2，实际只剩 1 字节。
        for field, block in (("name", b"\x00\x02x"), ("value", b"\x00\x01x\x02y")):
            with self.subTest(field=field):
                with self.assertRaisesRegex(hpack.HPACKDecodingError, "Truncated header block"):
                    hpack.Decoder().decode(block)

    def test_invalid_huffman_padding(self):
        # :authority 的值标记为 Huffman 编码，末尾填充位应全为 1。
        with self.assertRaisesRegex(hpack.HPACKDecodingError, "Huffman"):
            hpack.Decoder().decode(b"\x01\x81\x00")

    def test_table_size_update_after_header(self):
        # 先发送 :method GET，再更新动态表容量，违反更新必须位于块首的规则。
        with self.assertRaisesRegex(hpack.HPACKDecodingError, "Table size update"):
            hpack.Decoder().decode(b"\x82\x20")

    def test_table_size_update_exceeds_allowed_limit(self):
        encoder = hpack.Encoder()
        decoder = hpack.Decoder()
        encoder.header_table_size = decoder.max_allowed_table_size + 1
        update = encoder.encode([])
        with self.assertRaises(hpack.InvalidTableSizeError):
            decoder.decode(update)

    def test_missing_required_table_size_reduction(self):
        decoder = hpack.Decoder()
        decoder.max_allowed_table_size = 256
        # 对端未先缩小动态表容量就发送了正常的首部。
        block = hpack.Encoder().encode([(":status", "200")])
        with self.assertRaises(hpack.InvalidTableSizeError):
            decoder.decode(block)


def run_example(filename):
    """执行原示例，按动态表容量记录实际编码结果，并捕获标准输出。"""
    blocks = {}

    class RecordingEncoder(hpack.Encoder):
        def encode(self, headers, huffman=True):
            block = super().encode(headers, huffman=huffman)
            blocks.setdefault(self.header_table_size, []).append(block)
            return block

    script = Path(__file__).resolve().parent / "examples_local" / filename
    output = StringIO()
    # 示例会向 sys.path 插入 src，使用副本避免影响后续测试。
    with (
        patch.object(sys, "path", sys.path.copy()),
        patch.object(hpack, "Encoder", RecordingEncoder),
        redirect_stdout(output),
    ):
        runpy.run_path(str(script), run_name="__main__")
    return blocks, output.getvalue()


class TestEx05Compose(unittest.TestCase):
    def setUp(self):
        blocks, self.output = run_example("ex05_compose.py")
        (request_blocks,) = blocks.values()
        (self.block,) = request_blocks
        self.fields = dict(hpack.Decoder().decode(self.block))

    def test_search_target_and_query(self):
        self.assertEqual(self.fields[":method"], "POST")
        self.assertEqual(self.fields[":scheme"], "https")
        self.assertEqual(self.fields[":authority"], "shop.example.org")
        target = urlsplit(self.fields[":path"])
        self.assertEqual(target.path, "/api/products/search")
        self.assertTrue(target.query.isascii())
        self.assertEqual(parse_qs(target.query), {"category": ["文具"], "sort": ["price"]})

    def test_json_content_length_counts_utf8_bytes(self):
        self.assertEqual(self.fields["content-type"], "application/json")
        self.assertIn("JSON 请求体：", self.output)
        body = self.output.split("JSON 请求体：", 1)[1].splitlines()[0].strip()
        self.assertEqual(json.loads(body), {"keyword": "铅笔", "max_price": 10})
        byte_count = len(body.encode("utf-8"))
        self.assertGreater(byte_count, len(body))
        self.assertEqual(self.fields["content-length"], str(byte_count))
        self.assertIn(f"HPACK 首部块 {len(self.block)} 字节，JSON 请求体 {byte_count} 字节", self.output)


class TestEx06Options(unittest.TestCase):
    def setUp(self):
        self.blocks, self.output = run_example("ex06_options.py")
        self.decoder = hpack.Decoder()
        self.decoder.max_allowed_table_size = 43

    def check_repeated_field(self, capacity):
        update, first, second = self.blocks[capacity]
        self.assertEqual(self.decoder.decode(update), [])
        self.assertEqual(self.decoder.header_table_size, capacity)
        for block in (first, second):
            self.assertEqual(self.decoder.decode(block), [("x-color", "blue")])
        self.assertIn(f"动态表 {capacity} 字节：首次 {len(first)} 字节，重复 {len(second)} 字节", self.output)
        return first, second

    def test_one_byte_too_small_repeats_literal(self):
        first, second = self.check_repeated_field(42)
        self.assertEqual(second, first)

    def test_exact_fit_reuses_dynamic_index(self):
        first, second = self.check_repeated_field(43)
        self.assertLess(len(second), len(first))
        self.assertEqual(len(second), 1)

    def test_excess_capacity_rejected_before_sending_fields(self):
        (update,) = self.blocks[44]
        with self.assertRaises(hpack.InvalidTableSizeError):
            self.decoder.decode(update)
        self.assertIn("InvalidTableSizeError", self.output)


class TestUnicodeParameters(unittest.TestCase):
    # 两种写法的 café 应各自保留原始码点序列。
    values = ("", "HPACK", "café", "cafe\u0301", "中文", "你好，世界🌏")

    def test_round_trip_by_huffman_and_raw_mode(self):
        for value, huffman, raw in product(self.values, (False, True), (False, True)):
            with self.subTest(value=value, huffman=huffman, raw=raw):
                headers = [("x-greeting", value)]
                expected = [(b"x-greeting", value.encode("utf-8"))] if raw else headers
                block = hpack.Encoder().encode(headers, huffman=huffman)
                self.assertEqual(hpack.Decoder().decode(block, raw=raw), expected)

    def test_header_list_limit_counts_utf8_bytes(self):
        for value, huffman in product(self.values, (False, True)):
            with self.subTest(value=value, huffman=huffman):
                headers = [("x-greeting", value)]
                block = hpack.Encoder().encode(headers, huffman=huffman)
                # 按解压后的 UTF-8 字节数加上每个字段的 32 字节固定开销计算。
                size = 32 + len(b"x-greeting") + len(value.encode("utf-8"))
                self.assertEqual(hpack.Decoder(max_header_list_size=size).decode(block), headers)
                with self.assertRaises(hpack.OversizedHeaderListError):
                    hpack.Decoder(max_header_list_size=size - 1).decode(block)


if __name__ == "__main__":
    unittest.main()
