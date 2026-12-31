"""用字符串长度计量容量，观察写入、覆盖和淘汰对 currsize 的影响。"""

from cachetools import FIFOCache


def main():
    cache = FIFOCache(maxsize=10, getsizeof=len)

    def check(action, expected_size, expected_keys):
        keys = list(cache)
        print(f"{action}，键 {keys}，条目数 {len(cache)}，currsize={cache.currsize}")
        assert cache.currsize == expected_size
        assert keys == expected_keys

    check("初始状态", 0, [])
    cache["a"] = "cat"
    check("写入 a=cat", 3, ["a"])
    cache["b"] = "hi"
    check("写入 b=hi", 5, ["a", "b"])
    cache["b"] = "bird"
    check("覆盖 b=bird", 7, ["a", "b"])
    cache["c"] = "dog"
    check("写入 c=dog", 10, ["a", "b", "c"])

    # 写入 6 个字符时，只淘汰 a 还不够，必须再淘汰 b。
    cache["d"] = "orange"
    check("写入 d=orange", 9, ["c", "d"])

    try:
        cache["e"] = "x" * 11
    except ValueError as error:
        check(f"写入 11 个字符触发 ValueError({error})", 9, ["c", "d"])
    else:
        raise AssertionError("单个值超过容量上限时应拒绝写入")

    cache["d"] = "ox"
    check("覆盖 d=ox", 5, ["c", "d"])
    del cache["c"]
    check("删除 c", 2, ["d"])


if __name__ == "__main__":
    main()
