"""用同一假时钟比较商品信息在 TLRUCache 和 TTLCache 中的有效期。"""

from cachetools import TLRUCache, TTLCache

LIFETIMES = {"name": 8, "stock": 2, "price": 5}


def ttu(key, value, now):
    # ttu 返回到期时刻，本例只根据键选择存活时长。
    return now + LIFETIMES[key]


def main():
    now = [10]
    tlru = TLRUCache(maxsize=3, ttu=ttu, timer=lambda: now[0])
    ttl = TTLCache(maxsize=3, ttl=5, timer=lambda: now[0])
    for cache in (tlru, ttl):
        cache["name"] = "铅笔"
        cache["stock"] = 100
        cache["price"] = 2

    print(f"t={now[0]} 同时写入商品名称、库存和价格")
    all_keys = ["name", "stock", "price"]
    for time, expected_tlru, expected_ttl in (
        (11, all_keys, all_keys),
        (12, ["name", "price"], all_keys),
        (15, ["name"], []),
        (18, [], []),
    ):
        now[0] = time
        tlru_keys = list(tlru)
        ttl_keys = list(ttl)
        print(f"t={time} TLRU 有效键 {tlru_keys}，TTL 有效键 {ttl_keys}")
        assert tlru_keys == expected_tlru
        assert ttl_keys == expected_ttl


if __name__ == "__main__":
    main()
