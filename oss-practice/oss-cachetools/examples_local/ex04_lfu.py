"""演示 LFUCache 如何淘汰刚刚读过但使用次数最少的键。"""

from cachetools import LFUCache


def main():
    cache = LFUCache(maxsize=3)
    cache["a"] = 1
    cache["b"] = 2
    cache["c"] = 3

    # 首次写入计为一次使用，最后读取频次最低的 c。
    for key, reads in (("a", 20), ("b", 5), ("c", 1)):
        for _ in range(reads):
            _ = cache[key]
        print(f"{key} 读取 {reads} 次，含首次写入共使用 {reads + 1} 次")

    print("最后读取的是 c，预计写入 d 时淘汰 c")
    before = list(cache)
    cache["d"] = 4
    evicted = [key for key in before if key not in cache]
    print(f"实际淘汰 {evicted}，剩余键 {list(cache)}")
    assert evicted == ["c"]
    assert set(cache) == {"a", "b", "d"}


if __name__ == "__main__":
    main()
