"""本地 frozendict 的核心 API、边界、错误路径与示例测试。"""

import json
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unicodedata import normalize
from unittest.mock import patch


ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
# 两个示例也会修改 sys.path，导入后统一恢复。
with patch.object(sys, "path", [str(SRC), str(ROOT), *sys.path]):
    import frozendict as package
    from frozendict import deepfreeze, frozendict
    from examples_local import ex05_compose, ex06_options

if Path(package.__file__).resolve() != SRC / "frozendict" / "__init__.py":
    raise ImportError("未加载当前项目 src/ 下的 frozendict")


class TestFrozenDict(unittest.TestCase):
    def setUp(self):
        self.config = frozendict(timeout=10, retries=2)

    def test_construction(self):
        self.assertEqual(len(frozendict()), 0)
        source = {"timeout": 10, "retries": 2}
        snapshot = frozendict(source)
        source["timeout"] = 30
        self.assertEqual(snapshot, self.config)
        self.assertEqual(frozendict([("timeout", 10), ("retries", 2)]), snapshot)

    def test_fromkeys(self):
        result = frozendict.fromkeys(["a", "b"], 0)
        self.assertIsInstance(result, frozendict)
        self.assertEqual(result, {"a": 0, "b": 0})

    def test_lookup_and_defaults(self):
        self.assertEqual(len(self.config), 2)
        self.assertIn("retries", self.config)
        self.assertEqual(self.config["timeout"], 10)
        self.assertIsNone(self.config.get("debug"))
        self.assertIs(self.config.get("debug", False), False)
        with self.assertRaises(KeyError):
            self.config["debug"]

    def test_iteration_and_views(self):
        self.assertEqual(list(self.config), ["timeout", "retries"])
        self.assertEqual(list(reversed(self.config)), ["retries", "timeout"])
        self.assertEqual(list(self.config.keys()), ["timeout", "retries"])
        self.assertEqual(list(self.config.values()), [10, 2])
        self.assertEqual(list(self.config.items()), [("timeout", 10), ("retries", 2)])

    def test_positional_access(self):
        self.assertEqual(self.config.key(), "timeout")
        self.assertEqual(self.config.value(1), 2)
        self.assertEqual(self.config.item(-1), ("retries", 2))
        with self.assertRaises(IndexError):
            self.config.item(2)

    def test_in_place_changes_are_rejected(self):
        with self.assertRaises(TypeError):
            self.config["timeout"] = 30
        with self.assertRaises(TypeError):
            del self.config["retries"]
        with self.assertRaises(AttributeError):
            self.config.update(timeout=30)
        self.assertEqual(self.config, {"timeout": 10, "retries": 2})

    def test_set_adds_and_replaces(self):
        updated = self.config.set("debug", True).set("timeout", 30)
        self.assertIsInstance(updated, frozendict)
        self.assertEqual(updated, {"timeout": 30, "retries": 2, "debug": True})
        self.assertEqual(self.config, {"timeout": 10, "retries": 2})

    def test_delete(self):
        reduced = self.config.delete("timeout")
        self.assertIsInstance(reduced, frozendict)
        self.assertEqual(reduced, {"retries": 2})
        self.assertIn("timeout", self.config)
        with self.assertRaises(KeyError):
            reduced.delete("timeout")

    def test_setdefault_returns_a_mapping(self):
        self.assertIs(self.config.setdefault("timeout", 30), self.config)
        updated = self.config.setdefault("debug", False)
        self.assertIsInstance(updated, frozendict)
        self.assertIs(updated["debug"], False)
        self.assertNotIn("debug", self.config)

    def test_merge_uses_right_hand_values(self):
        merged = self.config | {"timeout": 30, "debug": True}
        self.assertIsInstance(merged, frozendict)
        self.assertEqual(merged, {"timeout": 30, "retries": 2, "debug": True})
        self.assertEqual(self.config, {"timeout": 10, "retries": 2})

    def test_shallow_copy(self):
        self.assertIs(self.config.copy(), self.config)

    def test_hash_and_equality_ignore_insertion_order(self):
        reordered = frozendict(retries=2, timeout=10)
        self.assertEqual(self.config, reordered)
        self.assertEqual(hash(self.config), hash(reordered))
        cache = {self.config: "cached"}
        self.assertEqual(cache[reordered], "cached")

    def test_list_value_is_allowed_but_prevents_hashing(self):
        config = frozendict(ports=[80, 443])
        self.assertEqual(config["ports"], [80, 443])
        with self.assertRaises(TypeError):
            hash(config)


class TestFrozenDictEdgeCases(unittest.TestCase):
    def test_empty_inputs(self):
        for empty in (frozendict({}), frozendict([]), frozendict.fromkeys([])):
            self.assertFalse(empty)
            self.assertEqual(list(empty.items()), [])
            self.assertEqual(empty.get("missing", 0), 0)
            with self.assertRaises(KeyError):
                empty.delete("missing")

    def test_empty_positional_access(self):
        empty = frozendict()
        for lookup in (empty.key, empty.value, empty.item):
            with self.subTest(method=lookup.__name__):
                with self.assertRaises(IndexError):
                    lookup()
                with self.assertRaises(IndexError):
                    lookup(-1)

    def test_delete_last_item(self):
        original = frozendict(only=1)
        result = original.delete("only")
        self.assertIsInstance(result, frozendict)
        self.assertEqual(result, {})
        self.assertEqual(original, {"only": 1})

    def test_none_is_not_a_mapping(self):
        with self.assertRaises(TypeError):
            frozendict(None)

    def test_none_key_and_value_are_distinct_from_missing(self):
        data = frozendict().setdefault(None)
        self.assertIn(None, data)
        self.assertIsNone(data.get(None, "fallback"))
        self.assertIs(data.setdefault(None, "replacement"), data)
        self.assertEqual(data.get("missing", "fallback"), "fallback")

    def test_large_integer_keys_and_values(self):
        large = 2**1024
        data = frozendict({large: -large, -large: large})
        self.assertEqual(data[large], -large)
        self.assertEqual(data[-large], large)
        self.assertEqual(data.set(large, 0), {large: 0, -large: large})

    def test_index_boundaries(self):
        data = frozendict(a=1, b=2)
        self.assertEqual(data.item(-len(data)), ("a", 1))
        self.assertEqual(data.item(len(data) - 1), ("b", 2))
        for index in (-len(data) - 1, len(data), -sys.maxsize, sys.maxsize):
            with self.subTest(index=index):
                with self.assertRaises(IndexError):
                    data.item(index)

    def test_duplicate_and_empty_string_keys(self):
        data = frozendict([("", 1), ("行\n列", 2), ("", 3)])
        self.assertEqual(list(data.items()), [("", 3), ("行\n列", 2)])

    def test_unhashable_key_is_rejected(self):
        data = frozendict(a=1)
        with self.assertRaises(TypeError):
            data.set([], 2)
        self.assertEqual(data, {"a": 1})


class TestFrozenDictErrors(unittest.TestCase):
    def test_constructor_rejects_multiple_mappings(self):
        with self.assertRaises(TypeError):
            frozendict({"a": 1}, {"b": 2})

    def test_constructor_rejects_wrong_pair_length(self):
        for pair in ((), ("b",), ("b", 2, 3)):
            with self.subTest(pair=pair):
                with self.assertRaises(ValueError):
                    frozendict([("a", 1), pair])

    def test_fromkeys_rejects_unhashable_key(self):
        with self.assertRaises(TypeError):
            frozendict.fromkeys(["valid", []])

    def test_positional_access_rejects_non_integer(self):
        data = frozendict(a=1)
        for lookup in (data.key, data.value, data.item):
            with self.subTest(method=lookup.__name__):
                with self.assertRaises(TypeError):
                    lookup("0")

    def test_merge_rejects_sequence_of_pairs(self):
        data = frozendict(a=1)
        with self.assertRaises(TypeError):
            data |= [("b", 2)]
        self.assertEqual(data, {"a": 1})

    def test_get_rejects_unhashable_key_even_with_default(self):
        data = frozendict(a=1)
        with self.assertRaises(TypeError):
            data.get([], "fallback")


class TestDeepFreeze(unittest.TestCase):
    def test_none_and_empty_containers(self):
        self.assertIsNone(deepfreeze(None))
        result = deepfreeze([{}, [], set(), bytearray(), None])
        self.assertEqual(result, (frozendict(), (), frozenset(), b"", None))
        self.assertIsInstance(result[0], frozendict)
        self.assertIsInstance(result[2], frozenset)
        self.assertIsInstance(result[3], bytes)

    def test_nested_containers(self):
        source = {"groups": [{"tags": {"a", "b"}}]}
        result = deepfreeze(source)
        self.assertIsInstance(result, frozendict)
        self.assertIsInstance(result["groups"], tuple)
        group = result["groups"][0]
        self.assertIsInstance(group, frozendict)
        self.assertIsInstance(group["tags"], frozenset)
        source["groups"][0]["tags"].add("c")
        self.assertEqual(group["tags"], {"a", "b"})

    def test_mutable_value_inside_tuple(self):
        self.assertEqual(deepfreeze(([1, 2],)), ((1, 2),))

    def test_custom_converter_only_affects_one_call(self):
        source = {"formats": ["png", "jpg", "png"]}
        result = deepfreeze(source, custom_converters={list: frozenset})
        self.assertIsInstance(result["formats"], frozenset)
        self.assertEqual(result["formats"], {"png", "jpg"})
        self.assertEqual(deepfreeze(source)["formats"], ("png", "jpg", "png"))

    def test_register_and_unregister(self):
        class Count:
            def __init__(self, value):
                self.value = value

        def freeze_count(count):
            return count.value

        count = Count(3)
        package.register(Count, freeze_count)
        try:
            self.assertIs(package.getFreezeConversionMap()[Count], freeze_count)
            self.assertEqual(deepfreeze(count), 3)
        finally:
            package.unregister(Count)
        self.assertNotIn(Count, package.getFreezeConversionMap())
        # 注销后，deepfreeze 默认递归冻结对象的 __dict__。
        result = deepfreeze(count)
        self.assertIsInstance(result, frozendict)
        self.assertEqual(result, {"value": 3})


class TestDeepFreezeErrors(unittest.TestCase):
    def test_unsupported_nested_value(self):
        class Unfreezable:
            __slots__ = ()
            __hash__ = None

        with self.assertRaises(TypeError):
            deepfreeze({"items": [Unfreezable()]})

    def test_invalid_custom_converters(self):
        for option in ("custom_converters", "custom_inverse_converters"):
            for rules in ({"list": tuple}, {list: None}):
                with self.subTest(option=option, rules=rules):
                    with self.assertRaisesRegex(ValueError, option):
                        deepfreeze([1], **{option: rules})

    def test_converter_exception_propagates_without_changing_input(self):
        def reject_list(items):
            raise ValueError("不允许列表")

        source = {"values": [1, 2]}
        with self.assertRaisesRegex(ValueError, "不允许列表"):
            deepfreeze(source, custom_converters={list: reject_list})
        self.assertEqual(source, {"values": [1, 2]})

    def test_invalid_registration_leaves_rules_unchanged(self):
        before = package.getFreezeConversionMap()
        with self.assertRaises(ValueError):
            package.register("list", tuple)
        with self.assertRaises(ValueError):
            package.register(list, None)
        self.assertEqual(package.getFreezeConversionMap(), before)

    def test_unregister_unknown_type(self):
        class Unregistered:
            pass

        for inverse in (False, True):
            with self.subTest(inverse=inverse):
                with self.assertRaises(package.FreezeError):
                    package.unregister(Unregistered, inverse=inverse)


class TestEx05Compose(unittest.TestCase):
    def report_rows(self):
        with redirect_stdout(StringIO()) as output:
            ex05_compose.main()
        return [json.loads(line) for line in output.getvalue().splitlines()]

    def test_groups_jobs_regardless_of_field_order(self):
        self.assertEqual(self.report_rows(), [
            {"paper": "A4", "mode": "黑白", "count": 2},
            {"paper": "A4", "mode": "彩色", "count": 1},
        ])

    def test_most_frequent_group_comes_first_even_if_seen_last(self):
        jobs = [
            {"mode": "彩色", "paper": "A4"},
            {"paper": "A4", "mode": "黑白"},
            {"mode": "黑白", "paper": "A4"},
        ]
        with patch.object(ex05_compose, "JOBS", json.dumps(jobs)):
            rows = self.report_rows()
        self.assertEqual([row["count"] for row in rows], [2, 1])
        self.assertEqual(rows[0]["mode"], "黑白")


class TestEx06Options(unittest.TestCase):
    def test_keeps_empty_batches_and_preserves_order(self):
        batches = (None, ["读取"], [], None, ["导出"])
        self.assertEqual(ex06_options.active_batches(batches), [["读取"], [], ["导出"]])

    def test_no_active_batches(self):
        for batches in ((), (None, None)):
            with self.subTest(batches=batches):
                self.assertEqual(ex06_options.active_batches(batches), [])

    def test_inverse_converter_only_affects_one_call(self):
        batches = (["校验"], None, [])
        result = deepfreeze(
            batches, custom_inverse_converters={tuple: ex06_options.active_batches}
        )
        self.assertEqual(result, (("校验",), ()))
        self.assertEqual(batches, (["校验"], None, []))
        self.assertEqual(deepfreeze(batches), (("校验",), None, ()))


class TestUnicodeKeys(unittest.TestCase):
    def test_lookup_before_and_after_nfc(self):
        prices = frozendict({"乌龙茶": 12, "🍋茶": 15, "café": 18, "抹茶ラテ": 20})
        # 查询键、直接查询的结果、NFC 规范化后查询的结果。
        cases = (
            ("乌龙茶", 12, 12),
            ("🍋茶", 15, 15),
            ("抹茶ラテ", 20, 20),
            ("café", 18, 18),
            ("cafe\u0301", None, 18),
            ("ｃafé", None, None),  # NFC 保留全角字符
            ("乌龙茶 ", None, None),
        )
        for query, direct, normalized in cases:
            with self.subTest(query=ascii(query)):
                self.assertEqual(prices.get(query), direct)
                self.assertEqual(prices.get(normalize("NFC", query)), normalized)

    def test_set_adds_or_replaces_unicode_keys(self):
        prices = frozendict({"café": 18})
        query = "cafe\u0301"
        cases = (
            (query, {"café": 18, query: 16}),
            (normalize("NFC", query), {"café": 16}),
            ("🍋茶", {"café": 18, "🍋茶": 16}),
        )
        for key, expected in cases:
            with self.subTest(key=ascii(key)):
                updated = prices.set(key, 16)
                self.assertIsInstance(updated, frozendict)
                self.assertEqual(updated, expected)
                self.assertEqual(prices, {"café": 18})


if __name__ == "__main__":
    unittest.main()
