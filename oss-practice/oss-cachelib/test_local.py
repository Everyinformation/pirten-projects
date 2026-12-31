"""用 unittest 验证本地 SimpleCache 的基本用法和核心 API。"""

import io
import sys
import unittest
from contextlib import redirect_stdout
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from cachelib import SimpleCache
from examples_local import ex05_compose, ex06_options, ex07_unicode


class SimpleCacheTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cache = SimpleCache(default_timeout=60)

    def test_set_get_delete(self) -> None:
        self.assertIsNone(self.cache.get("message"))
        self.assertTrue(self.cache.set("message", "Hello"))
        self.assertTrue(self.cache.has("message"))
        self.assertEqual(self.cache.get("message"), "Hello")
        self.assertTrue(self.cache.delete("message"))
        self.assertFalse(self.cache.has("message"))
        self.assertIsNone(self.cache.get("message"))

    def test_set_overwrites_value(self) -> None:
        self.cache.set("stock", 12)
        self.assertTrue(self.cache.set("stock", 0))
        self.assertEqual(self.cache.get("stock"), 0)

    def test_add_preserves_existing_value(self) -> None:
        self.assertTrue(self.cache.add("stock", 12))
        self.assertFalse(self.cache.add("stock", 5))
        self.assertEqual(self.cache.get("stock"), 12)

    def test_has_distinguishes_cached_none_from_miss(self) -> None:
        self.cache.set("empty", None)
        self.assertIsNone(self.cache.get("empty"))
        self.assertTrue(self.cache.has("empty"))
        self.assertFalse(self.cache.has("missing"))

    def test_set_many_and_get_many_in_query_order(self) -> None:
        written = self.cache.set_many({"apple": 3, "pear": 5})
        self.assertCountEqual(written, ["apple", "pear"])
        values = self.cache.get_many("pear", "orange", "apple", "pear")
        self.assertEqual(values, [5, None, 3, 5])

    def test_get_dict_includes_missing_keys(self) -> None:
        self.cache.set("apple", 3)
        self.assertEqual(
            self.cache.get_dict("apple", "pear"), {"apple": 3, "pear": None}
        )

    def test_delete_many_keeps_unrelated_keys(self) -> None:
        self.cache.set_many({"apple": 3, "pear": 5, "orange": 7})
        deleted = self.cache.delete_many("apple", "missing", "pear")
        self.assertCountEqual(deleted, ["apple", "missing", "pear"])
        remaining = self.cache.get_many("apple", "pear", "orange")
        self.assertEqual(remaining, [None, None, 7])

    def test_clear_removes_all_keys(self) -> None:
        self.cache.set_many({"apple": 3, "pear": 5})
        self.assertTrue(self.cache.clear())
        self.assertEqual(self.cache.get_many("apple", "pear"), [None, None])

    def test_inc_and_dec_update_counter(self) -> None:
        self.assertEqual(self.cache.inc("count"), 1)
        self.assertEqual(self.cache.inc("count", delta=4), 5)
        self.assertEqual(self.cache.dec("count", delta=3), 2)
        self.assertEqual(self.cache.get("count"), 2)

    def test_default_timeout_expires(self) -> None:
        # 模拟时间推进，避免实际等待 60 秒。
        with patch("cachelib.simple.time", return_value=1000) as now:
            self.cache.set("message", "Hello")
            now.return_value = 1059
            self.assertEqual(self.cache.get("message"), "Hello")
            now.return_value = 1060
            self.assertIsNone(self.cache.get("message"))
            self.assertFalse(self.cache.has("message"))

    def test_zero_timeout_overrides_default_for_batch(self) -> None:
        with patch("cachelib.simple.time", return_value=1000) as now:
            self.cache.set_many({"apple": 3, "pear": 5}, timeout=0)
            now.return_value = 1061
            self.assertEqual(self.cache.get_many("apple", "pear"), [3, 5])

    def test_empty_and_special_keys_are_distinct(self) -> None:
        self.cache.set("", "")
        self.cache.set(" ", "space")
        self.cache.set("商品/绿茶 50g", 12)
        self.assertEqual(self.cache.get(""), "")
        self.assertEqual(self.cache.get(" "), "space")
        self.assertEqual(self.cache.get("商品/绿茶 50g"), 12)

    def test_empty_batches_leave_cache_unchanged(self) -> None:
        self.cache.set("stock", 12)
        self.assertEqual(self.cache.set_many({}), [])
        self.assertEqual(self.cache.get_many(), [])
        self.assertEqual(self.cache.get_dict(), {})
        self.assertEqual(self.cache.delete_many(), [])
        self.assertEqual(self.cache.get("stock"), 12)

    def test_empty_values_keep_their_types(self) -> None:
        for value in (False, 0, b"", [], {}):
            with self.subTest(value=value):
                self.cache.set("value", value)
                result = self.cache.get("value")
                self.assertIs(type(result), type(value))
                self.assertEqual(result, value)

    def test_add_does_not_replace_cached_none(self) -> None:
        self.assertTrue(self.cache.add("key", None))
        self.assertFalse(self.cache.add("key", "replacement"))
        self.assertTrue(self.cache.has("key"))
        self.assertIsNone(self.cache.get("key"))

    def test_counter_crosses_signed_64_bit_limit(self) -> None:
        limit = 2**63
        self.cache.set("count", limit - 1)
        self.assertEqual(self.cache.inc("count"), limit)
        self.assertEqual(self.cache.dec("count", delta=2 * limit + 1), -limit - 1)
        self.assertEqual(self.cache.get("count"), -limit - 1)

    def test_negative_timeout_allows_immediate_replacement(self) -> None:
        self.cache.set("key", "old", timeout=-1)
        self.assertFalse(self.cache.has("key"))
        self.assertIsNone(self.cache.get("key"))
        self.assertTrue(self.cache.add("key", "new"))
        self.assertEqual(self.cache.get("key"), "new")

    def test_subsecond_timeout_rounds_up_to_one_second(self) -> None:
        with patch("cachelib.simple.time", return_value=1000) as now:
            self.cache.set("key", "value", timeout=timedelta(microseconds=1))
            now.return_value = 1000.5
            self.assertEqual(self.cache.get("key"), "value")
            now.return_value = 1001
            self.assertIsNone(self.cache.get("key"))

    def test_invalid_timeout_preserves_previous_value(self) -> None:
        self.cache.set("stock", 12)
        with self.assertRaises(TypeError):
            self.cache.set("stock", 99, timeout="60")
        self.assertEqual(self.cache.get("stock"), 12)

    def test_invalid_default_timeout_rejected_at_creation(self) -> None:
        with self.assertRaisesRegex(TypeError, "timeout"):
            SimpleCache(default_timeout="60")

    def test_unhashable_key_rejected(self) -> None:
        key = ["stock"]
        with self.assertRaises(TypeError):
            self.cache.set(key, 12)
        with self.assertRaises(TypeError):
            self.cache.get(key)

    def test_invalid_batch_timeout_leaves_all_keys_unchanged(self) -> None:
        self.cache.set("apple", 3)
        with self.assertRaises(TypeError):
            self.cache.set_many({"apple": 9, "pear": 5}, timeout="invalid")
        self.assertEqual(self.cache.get("apple"), 3)
        self.assertFalse(self.cache.has("pear"))

    def test_unserializable_value_preserves_previous_value(self) -> None:
        self.cache.set("items", [1, 2])
        # 默认的 pickle 序列化器无法保存生成器。
        with self.assertRaises(TypeError):
            self.cache.set("items", (n for n in range(3)))
        self.assertEqual(self.cache.get("items"), [1, 2])

    def test_counter_rejects_non_numeric_value(self) -> None:
        self.cache.set("count", "unknown")
        for operation in (self.cache.inc, self.cache.dec):
            with self.subTest(operation=operation.__name__):
                with self.assertRaises(TypeError):
                    operation("count")
                self.assertEqual(self.cache.get("count"), "unknown")

    def test_invalid_delta_does_not_create_counter(self) -> None:
        for operation in (self.cache.inc, self.cache.dec):
            with self.subTest(operation=operation.__name__):
                with self.assertRaises(TypeError):
                    operation("count", delta="1")
                self.assertFalse(self.cache.has("count"))

    def test_delete_missing_key_returns_false(self) -> None:
        self.assertIs(self.cache.delete("missing"), False)


class SalesSummaryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cache = SimpleCache()
        self.sales = "product,quantity\n绿茶,3\n红茶,2\n绿茶,4\n"
        self.enterContext(redirect_stdout(io.StringIO()))
        # 保留实际的 CSV 解析逻辑，通过调用次数判断是否复用了缓存。
        self.reader = self.enterContext(
            patch.object(ex05_compose.csv, "DictReader", wraps=ex05_compose.csv.DictReader)
        )

    def test_repeated_csv_is_parsed_once(self) -> None:
        for _ in range(2):
            summary = ex05_compose.sales_summary(self.cache, self.sales)
            self.assertEqual(summary, {"绿茶": 7, "红茶": 2})
        self.reader.assert_called_once()

    def test_changed_csv_keeps_original_summary_cached(self) -> None:
        ex05_compose.sales_summary(self.cache, self.sales)
        updated = ex05_compose.sales_summary(self.cache, self.sales + "红茶,5\n")
        self.assertEqual(updated, {"绿茶": 7, "红茶": 7})
        original = ex05_compose.sales_summary(self.cache, self.sales)
        self.assertEqual(original, {"绿茶": 7, "红茶": 2})
        self.assertEqual(self.reader.call_count, 2)

    def test_summary_expires_after_60_seconds(self) -> None:
        with patch("cachelib.simple.time", return_value=1000) as now:
            ex05_compose.sales_summary(self.cache, self.sales)
            now.return_value = 1059
            ex05_compose.sales_summary(self.cache, self.sales)
            self.reader.assert_called_once()
            now.return_value = 1060
            summary = ex05_compose.sales_summary(self.cache, self.sales)
            self.assertEqual(summary, {"绿茶": 7, "红茶": 2})
            self.assertEqual(self.reader.call_count, 2)


class CacheOptionsTests(unittest.TestCase):
    def setUp(self) -> None:
        # 固定时间，排除自然过期。直接检查示例打印的数值和字典。
        with patch("cachelib.simple.time", return_value=1000), patch(
            "builtins.print"
        ) as output:
            ex06_options.main()
        self.timeout, self.after_three, self.after_four = (
            call.args[1] for call in output.call_args_list
        )

    def test_default_timeout_converts_minutes_to_seconds(self) -> None:
        self.assertEqual(self.timeout, 600)

    def test_fourth_write_evicts_earliest_expiring_entry(self) -> None:
        self.assertEqual(self.after_three, {"商品名": "绿茶", "库存": 12, "价格": 25})
        self.assertEqual(
            self.after_four,
            {"商品名": "绿茶", "库存": None, "价格": 25, "分类": "茶叶"},
        )


class UnicodeKeyTests(unittest.TestCase):
    def test_equivalent_spellings_share_a_cache_entry(self) -> None:
        cases = [
            ("mā", "ma\u0304", "妈"),
            ("chá", "cha\u0301", "茶 🍵"),
            ("mǎ", "ma\u030c", "马"),
            ("mà", "ma\u0300", "骂"),
            ("lǜ", "lu\u0308\u0300", "绿"),
        ]
        for composed, decomposed, value in cases:
            with self.subTest(pinyin=composed):
                cache = SimpleCache()
                cache.set(ex07_unicode.pinyin_key(composed), value)
                self.assertIsNone(cache.get("拼音/" + decomposed))
                key = ex07_unicode.pinyin_key(decomposed)
                self.assertEqual(key, "拼音/" + composed)
                self.assertEqual(cache.get(key), value)
                self.assertFalse(cache.add(key, "重复词条"))

    def test_distinct_spellings_keep_separate_entries(self) -> None:
        # NFC 保留声调、变音符号和大小写差异。
        cases = [("mā", "mǎ"), ("chá", "cha"), ("lǜ", "lù"), ("chá", "Chá")]
        for first, second in cases:
            with self.subTest(first=first, second=second):
                cache = SimpleCache()
                first_key = ex07_unicode.pinyin_key(first)
                second_key = ex07_unicode.pinyin_key(second)
                cache.set(first_key, first)
                self.assertTrue(cache.add(second_key, second))
                self.assertEqual(cache.get_many(first_key, second_key), [first, second])


if __name__ == "__main__":
    unittest.main()
