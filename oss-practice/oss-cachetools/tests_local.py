"""本地练习测试。运行命令为 PYTHONPATH=src python3 -B tests_local.py -v。"""

import unittest

from cachetools import (
    Cache,
    FIFOCache,
    LFUCache,
    LRUCache,
    RRCache,
    TLRUCache,
    TTLCache,
)


class CacheBoundaryMixin:
    def empty_cache(self, *, maxsize=3, **kwargs):
        return self.Cache(maxsize=maxsize, **kwargs)

    def test_zero_maxsize_rejects_default_size(self):
        cache = self.empty_cache(maxsize=0)
        with self.assertRaises(ValueError):
            cache["a"] = 1
        self.assertEqual(len(cache), 0)
        self.assertEqual(cache.currsize, 0)

    def test_zero_maxsize_accepts_zero_size_value(self):
        cache = self.empty_cache(maxsize=0, getsizeof=len)
        cache["a"] = ""
        self.assertEqual(cache["a"], "")
        self.assertEqual(len(cache), 1)
        self.assertEqual(cache.currsize, 0)

    def test_oversized_value_preserves_existing_entries(self):
        for key in ("new", "a"):
            with self.subTest(key=key):
                cache = self.empty_cache(maxsize=3, getsizeof=len)
                cache["a"] = "ab"
                cache["b"] = "c"
                with self.assertRaises(ValueError):
                    cache[key] = "abcd"
                self.assertEqual(list(cache), ["a", "b"])
                self.assertEqual(cache["a"], "ab")
                self.assertEqual(cache["b"], "c")
                self.assertEqual(cache.currsize, 3)

    def test_missing_key(self):
        cache = self.empty_cache()
        with self.assertRaises(KeyError):
            cache["missing"]
        with self.assertRaises(KeyError):
            del cache["missing"]
        with self.assertRaises(KeyError):
            cache.pop("missing")
        self.assertEqual(cache.get("missing", 42), 42)
        self.assertEqual(len(cache), 0)

    def test_popitem_on_empty_cache(self):
        cache = self.empty_cache()
        with self.assertRaises(KeyError):
            cache.popitem()
        self.assertEqual(len(cache), 0)
        self.assertEqual(cache.currsize, 0)


class TestCache(CacheBoundaryMixin, unittest.TestCase):
    Cache = Cache


class TestRRCache(CacheBoundaryMixin, unittest.TestCase):
    Cache = RRCache


class TestTLRUCache(CacheBoundaryMixin, unittest.TestCase):
    Cache = TLRUCache

    def empty_cache(self, **kwargs):
        return super().empty_cache(
            ttu=lambda key, value, now: now + 5, timer=lambda: 0, **kwargs
        )


class CacheTestMixin(CacheBoundaryMixin):
    def cache(self):
        cache = self.empty_cache()
        cache["a"] = 1
        cache["b"] = 2
        cache["c"] = 3
        return cache

    def test_eviction_without_reads(self):
        cache = self.cache()
        cache["d"] = 4
        self.assertEqual(list(cache), ["b", "c", "d"])
        self.assertEqual(cache.currsize, 3)

    def test_update_existing_key_when_full(self):
        cache = self.cache()
        cache["b"] = 20
        self.assertEqual(set(cache), {"a", "b", "c"})
        self.assertEqual(len(cache), 3)
        self.assertEqual(cache.currsize, 3)

        # 等淘汰完成后再读取 b，避免读取本身改变 LRU 的顺序。
        cache["d"] = 4
        self.assertEqual(set(cache), {"b", "c", "d"})
        cache["e"] = 5
        self.assertEqual(set(cache), {"b", "d", "e"})
        self.assertEqual(cache["b"], 20)

    def test_delete(self):
        cache = self.cache()
        del cache["a"]
        self.assertEqual(list(cache), ["b", "c"])
        self.assertEqual(cache.currsize, 2)
        with self.assertRaises(KeyError):
            cache["a"]
        with self.assertRaises(KeyError):
            del cache["a"]

        cache["d"] = 4
        self.assertEqual(list(cache), ["b", "c", "d"])
        cache["e"] = 5
        self.assertEqual(list(cache), ["c", "d", "e"])

    def test_clear_and_reuse(self):
        cache = self.cache()
        cache.clear()
        self.assertEqual(len(cache), 0)
        self.assertEqual(cache.currsize, 0)
        self.assertEqual(list(cache), [])
        with self.assertRaises(KeyError):
            cache.popitem()

        cache["d"] = 4
        cache["e"] = 5
        cache["f"] = 6
        cache["g"] = 7
        self.assertEqual(list(cache), ["e", "f", "g"])
        self.assertEqual(cache.currsize, 3)


class TestLRUCache(CacheTestMixin, unittest.TestCase):
    Cache = LRUCache

    def test_read_makes_key_most_recently_used(self):
        cache = self.cache()
        self.assertEqual(cache["a"], 1)
        cache["d"] = 4
        self.assertEqual(list(cache), ["a", "c", "d"])
        cache["e"] = 5
        self.assertEqual(list(cache), ["a", "d", "e"])
        cache["f"] = 6
        self.assertEqual(list(cache), ["d", "e", "f"])


class TestFIFOCache(CacheTestMixin, unittest.TestCase):
    Cache = FIFOCache

    def test_read_preserves_insertion_order(self):
        cache = self.cache()
        self.assertEqual(cache["a"], 1)
        cache["d"] = 4
        self.assertEqual(list(cache), ["b", "c", "d"])
        cache["e"] = 5
        self.assertEqual(list(cache), ["c", "d", "e"])
        cache["f"] = 6
        self.assertEqual(list(cache), ["d", "e", "f"])


class TestTTLCache(CacheTestMixin, unittest.TestCase):
    Cache = TTLCache

    def empty_cache(self, **kwargs):
        self.now = 0
        return super().empty_cache(ttl=5, timer=lambda: self.now, **kwargs)

    def test_expiration_boundary_and_lazy_cleanup(self):
        cache = self.empty_cache()
        cache["a"] = 1
        self.now = 2
        cache["b"] = 2

        self.now = 4
        self.assertEqual(cache["a"], 1)
        self.now = 5
        self.assertNotIn("a", cache)
        with self.assertRaises(KeyError):
            cache["a"]
        self.assertEqual(cache["b"], 2)

        # 先检查显式清理的结果，避免 len(cache) 提前移除过期条目。
        self.assertEqual(list(cache.expire()), [("a", 1)])
        self.assertEqual(cache.currsize, 1)
        self.now = 7
        self.assertNotIn("b", cache)
        self.assertEqual(len(cache), 0)
        self.assertEqual(list(cache.expire()), [])

    def test_update_restarts_ttl(self):
        cache = self.empty_cache()
        cache["a"] = 1
        self.now = 3
        cache["a"] = 10
        self.now = 5
        self.assertEqual(cache["a"], 10)
        self.now = 8
        self.assertEqual(list(cache.expire()), [("a", 10)])
        self.assertEqual(cache.currsize, 0)

    def test_insert_removes_expired_key_before_lru_eviction(self):
        cache = self.empty_cache()
        cache["a"] = 1
        self.now = 2
        cache["b"] = 2
        cache["c"] = 3
        self.now = 4
        self.assertEqual(cache["a"], 1)

        self.now = 5
        cache["d"] = 4
        self.assertEqual(list(cache), ["b", "c", "d"])


class TestLFUCache(CacheTestMixin, unittest.TestCase):
    Cache = LFUCache

    def test_least_frequent_key_is_evicted_even_if_read_last(self):
        cache = self.cache()
        for key, reads in (("a", 20), ("b", 5), ("c", 1)):
            for _ in range(reads):
                _ = cache[key]

        cache["d"] = 4
        self.assertEqual(set(cache), {"a", "b", "d"})
        self.assertNotIn("c", cache)

    def test_frequency_tie_evicts_least_recently_used_key(self):
        cache = self.cache()
        # a 的频次最高。c 和 b 频次相同，c 更早被读取。
        for key in ("a", "a", "c", "b"):
            _ = cache[key]

        cache["d"] = 4
        self.assertEqual(set(cache), {"a", "b", "d"})
        self.assertNotIn("c", cache)


if __name__ == "__main__":
    unittest.main()
