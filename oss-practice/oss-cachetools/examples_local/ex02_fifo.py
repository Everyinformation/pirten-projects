"""对比读取和不读取最早插入的键时，FIFOCache 的淘汰顺序。"""

from cachetools import FIFOCache


def run(read_first):
    cache = FIFOCache(maxsize=3)
    cache["a"] = 1
    cache["b"] = 2
    cache["c"] = 3
    print("初始键", list(cache))

    evicted = []
    for key, value in (("d", 4), ("e", 5), ("f", 6)):
        before = list(cache)
        if read_first:
            oldest = before[0]
            print(f"读取 {oldest} = {cache[oldest]}")

        cache[key] = value
        removed = [old for old in before if old not in cache]
        assert len(removed) == 1 and key in cache
        evicted.append(removed[0])
        print(f"写入 {key}，淘汰 {removed[0]}，剩余键 {list(cache)}")

    return evicted


def main():
    print("第一轮，直接写入")
    direct = run(read_first=False)
    print("第二轮，每次写入前先读取最早插入的键")
    after_reads = run(read_first=True)
    assert direct == after_reads == ["a", "b", "c"]
    print("两轮的淘汰顺序均为", " → ".join(direct))


if __name__ == "__main__":
    main()
