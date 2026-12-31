"""本地 six.py 在 Python 3 下的兼容接口测试。"""

import runpy
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

import six


class TestVersionFlags(unittest.TestCase):
    def test_flags_match_python_version(self):
        self.assertIs(six.PY2, sys.version_info.major == 2)
        self.assertIs(six.PY3, sys.version_info.major == 3)


class TestTypeAliases(unittest.TestCase):
    def test_string_types(self):
        self.assertEqual(six.string_types, (str,))
        self.assertIsInstance("six", six.string_types)
        self.assertNotIsInstance(b"six", six.string_types)

    def test_integer_types(self):
        self.assertIn(int, six.integer_types)
        self.assertEqual(six.integer_types, (int,))
        self.assertIsInstance(42, six.integer_types)
        self.assertNotIsInstance(4.2, six.integer_types)

    def test_text_type_is_str(self):
        self.assertIs(six.text_type, str)

    def test_binary_type_is_bytes(self):
        self.assertIs(six.binary_type, bytes)


class TestStringConversions(unittest.TestCase):
    def test_utf8_round_trip(self):
        for text in ("", "six", "中文 café 🌍"):
            with self.subTest(text=text):
                data = six.ensure_binary(text)
                self.assertIsInstance(data, bytes)
                self.assertEqual(data, text.encode("utf-8"))
                self.assertEqual(six.ensure_str(data), text)
                self.assertEqual(six.ensure_text(data), text)

    def test_matching_types_pass_through(self):
        text = "中文"
        data = b"\xff"
        self.assertIs(six.ensure_str(text), text)
        self.assertIs(six.ensure_text(text), text)
        self.assertIs(six.ensure_binary(data), data)

    def test_explicit_latin1_encoding(self):
        self.assertEqual(six.ensure_binary("café", encoding="latin-1"), b"caf\xe9")
        self.assertEqual(six.ensure_str(b"caf\xe9", encoding="latin-1"), "café")
        self.assertEqual(six.ensure_text(b"caf\xe9", encoding="latin-1"), "café")

    def test_invalid_utf8(self):
        for decode in (six.ensure_str, six.ensure_text):
            with self.subTest(function=decode.__name__):
                with self.assertRaises(UnicodeDecodeError):
                    decode(b"a\xff")
                self.assertEqual(decode(b"a\xff", errors="replace"), "a\ufffd")

    def test_non_ascii_with_ascii_encoding(self):
        with self.assertRaises(UnicodeEncodeError):
            six.ensure_binary("café", encoding="ascii")
        self.assertEqual(
            six.ensure_binary("café", encoding="ascii", errors="replace"), b"caf?"
        )


class TestExceptionHandling(unittest.TestCase):
    def test_reraise_preserves_type_and_traceback(self):
        for detach in (False, True):
            with self.subTest(detach=detach):
                original = ValueError("invalid input")
                try:
                    raise original
                except ValueError as exc:
                    original_tb = exc.__traceback__

                # 分离回溯后，重新抛出时必须使用显式传入的回溯。
                if detach:
                    original.__traceback__ = None

                # assertRaises 会清除异常的回溯，因此在 except 中直接检查。
                try:
                    six.reraise(ValueError, original, original_tb)
                except ValueError as exc:
                    self.assertIs(type(exc), ValueError)
                    self.assertIs(exc, original)
                    tb = exc.__traceback__
                    while tb.tb_next is not None:
                        tb = tb.tb_next
                    self.assertIs(tb, original_tb)
                else:
                    self.fail("six.reraise did not raise ValueError")

    def test_reraise_without_exception_instance(self):
        with self.assertRaises(KeyError) as caught:
            six.reraise(KeyError, None)
        self.assertIs(type(caught.exception), KeyError)

    def test_raise_from_explicit_cause(self):
        cause = ValueError("invalid input")
        with self.assertRaises(RuntimeError) as caught:
            try:
                raise cause
            except ValueError as exc:
                six.raise_from(RuntimeError("conversion failed"), exc)

        self.assertIs(caught.exception.__cause__, cause)
        self.assertIs(caught.exception.__context__, cause)
        self.assertTrue(caught.exception.__suppress_context__)

    def test_raise_from_none_suppresses_context(self):
        original = ValueError("invalid input")
        with self.assertRaises(RuntimeError) as caught:
            try:
                raise original
            except ValueError:
                six.raise_from(RuntimeError("conversion failed"), None)

        self.assertIsNone(caught.exception.__cause__)
        self.assertIs(caught.exception.__context__, original)
        self.assertTrue(caught.exception.__suppress_context__)


class TestIteritems(unittest.TestCase):
    def test_pairs_are_consumed_once(self):
        items = six.iteritems({"a": 10, "b": 20})
        self.assertIs(iter(items), items)
        self.assertCountEqual(items, [("a", 10), ("b", 20)])
        with self.assertRaises(StopIteration):
            next(items)

    def test_empty_dict(self):
        self.assertEqual(list(six.iteritems({})), [])


class TestMoves(unittest.TestCase):
    def test_queue_module(self):
        import queue
        from six.moves import queue as moved_queue

        self.assertIs(moved_queue, queue)

    def test_urllib_parse(self):
        from six.moves.urllib.parse import parse_qs, urlparse

        parts = urlparse("/books?tag=python&tag=six")
        self.assertEqual(parts.path, "/books")
        self.assertEqual(parse_qs(parts.query), {"tag": ["python", "six"]})

    def test_range_and_zip(self):
        from six.moves import range, zip

        pairs = zip(range(1, 3), ["python", "six"])
        self.assertEqual(list(pairs), [(1, "python"), (2, "six")])


class TestWithMetaclass(unittest.TestCase):
    def test_metaclass_adds_attribute(self):
        class LabelMeta(type):
            def __new__(mcls, name, bases, namespace):
                namespace["label"] = name.lower()
                return super().__new__(mcls, name, bases, namespace)

        class Book(six.with_metaclass(LabelMeta, object)):
            pass

        self.assertIs(type(Book), LabelMeta)
        self.assertEqual(Book.label, "book")

    def test_preserves_bases(self):
        class First:
            pass

        class Second:
            pass

        class Combined(six.with_metaclass(type, First, Second)):
            pass

        self.assertEqual(Combined.__bases__, (First, Second))


class TestLocalExamples(unittest.TestCase):
    def run_example(self, module, run_name="__main__"):
        # 示例会修改 sys.path，使用副本避免影响其他测试。
        with patch.object(sys, "path", sys.path.copy()):
            return runpy.run_module("examples_local." + module, run_name=run_name)

    def test_ex05_print_to_buffer(self):
        with redirect_stdout(StringIO()) as output:
            example = self.run_example("ex05_print")

        self.assertEqual(example["buffer"].getvalue(), "apples=3, pears=2\n")
        self.assertEqual(output.getvalue(), "buffer = 'apples=3, pears=2\\n'\n")

    def test_ex06_menu_output(self):
        with redirect_stdout(StringIO()) as output:
            self.run_example("ex06_compat_code")

        self.assertEqual(output.getvalue(), "1 · café\n2 · 绿茶\n")

    def test_ex06_menu_sorts_numbers_and_decodes_bytes(self):
        print_menu = self.run_example("ex06_compat_code", run_name=None)["print_menu"]
        with redirect_stdout(StringIO()) as output:
            print_menu({10: "牛奶", 2: "茶".encode("utf-8")})

        self.assertEqual(output.getvalue(), "2 · 茶\n10 · 牛奶\n")

    def test_ex06_empty_menu(self):
        print_menu = self.run_example("ex06_compat_code", run_name=None)["print_menu"]
        with redirect_stdout(StringIO()) as output:
            print_menu({})

        self.assertEqual(output.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
