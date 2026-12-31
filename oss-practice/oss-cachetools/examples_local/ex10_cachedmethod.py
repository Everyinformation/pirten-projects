"""验证两个商品实例各自缓存相同数量对应的总价。"""

from cachetools import CacheInfo, LRUCache, cachedmethod


class Product:
    def __init__(self, unit_price):
        self.unit_price = unit_price
        self.cache = LRUCache(maxsize=2)
        self.calls = 0

    @cachedmethod(lambda self: self.cache, info=True)
    def total(self, quantity):
        self.calls += 1
        return self.unit_price * quantity


def main():
    a = Product(unit_price=2)
    b = Product(unit_price=5)
    assert a.total.cache_key(3) == b.total.cache_key(3) == (3,)
    assert a.total.cache is not b.total.cache

    def show_totals():
        for name, product, expected in (("A", a, 6), ("B", b, 15)):
            result = product.total(3)
            print(
                f"{name} 总价 {result}，底层累计执行 {product.calls} 次，"
                f"{product.total.cache_info()}"
            )
            assert result == expected

    print("首次调用")
    show_totals()
    assert a.calls == b.calls == 1

    print("重复调用")
    show_totals()
    assert a.calls == b.calls == 1
    after_repeat = CacheInfo(hits=1, misses=1, maxsize=2, currsize=1)
    assert a.total.cache_info() == b.total.cache_info() == after_repeat

    print("只清空 A 的缓存后再次调用")
    a.total.cache_clear()
    assert a.total.cache_info() == CacheInfo(hits=0, misses=0, maxsize=2, currsize=0)
    assert b.total.cache_info() == after_repeat
    show_totals()
    assert a.calls == 2 and b.calls == 1
    assert a.total.cache_info() == CacheInfo(hits=0, misses=1, maxsize=2, currsize=1)
    assert b.total.cache_info() == CacheInfo(hits=2, misses=1, maxsize=2, currsize=1)


if __name__ == "__main__":
    main()
