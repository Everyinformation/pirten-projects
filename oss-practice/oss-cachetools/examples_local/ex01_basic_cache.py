"""演示 Cache 的基本存取、容量计算和超限淘汰。"""

from cachetools import Cache


def main():
    cache = Cache(maxsize=2)
    cache["a"] = 1
    cache["b"] = 2
    print("读取 a =", cache["a"])

    cache["a"] = 10
    print(f"更新后 a = {cache['a']}，容量 {cache.currsize}/{cache.maxsize}")
    assert cache["a"] == 10 and cache.currsize == 2

    # Cache 不保证淘汰顺序，比较写入前后的键即可找出被淘汰的条目。
    before = list(cache)
    cache["c"] = 3
    evicted = [key for key in before if key not in cache]
    print(f"写入 c 前的键 {before}，写入后 {list(cache)}，淘汰 {evicted}")
    assert len(evicted) == 1 and cache["c"] == 3
    assert len(cache) == cache.currsize == cache.maxsize

    missing = evicted[0]
    try:
        cache[missing]
    except KeyError as error:
        print(f"读取已淘汰的键触发 KeyError({error})")
    print(f"用 get 读取同一个键，返回“{cache.get(missing, '未命中')}”")

    # 按字符串长度计量时，写入一个值可能需要淘汰多个条目。
    words = Cache(maxsize=5, getsizeof=len)
    words["x"] = "ab"
    words["y"] = "cd"
    print(f"按字符数计量，{len(words)} 条，容量 {words.currsize}/{words.maxsize}")
    words["z"] = "wxyz"
    print(f"写入 wxyz 后的键 {list(words)}，容量 {words.currsize}/{words.maxsize}")
    assert list(words) == ["z"] and words.currsize == 4


if __name__ == "__main__":
    main()
