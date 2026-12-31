"""用相同的整数序列计时两种 LRU 函数缓存，供本地练习。"""

import functools
import timeit

from cachetools import LRUCache, cached

MAXSIZE = 64
CALLS = 16_384
REPEATS = 7


def square(n):
    return n * n


def run(func, inputs):
    for n in inputs:
        func(n)


def measure(func, inputs):
    # 在计时前核对结果。每次计时都从空缓存开始，清空操作不计时。
    func.cache_clear()
    for n in inputs:
        result = func(n)
        assert result == square(n)
    info = func.cache_info()

    times = timeit.repeat(
        lambda: run(func, inputs),
        setup=func.cache_clear,
        number=1,
        repeat=REPEATS,
    )
    assert func.cache_info() == info
    return info, min(times)


def main():
    custom = cached(cache=LRUCache(maxsize=MAXSIZE), info=True)(square)
    standard = functools.lru_cache(maxsize=MAXSIZE)(square)
    workloads = (
        (f"循环访问 {MAXSIZE} 个键", tuple(i % MAXSIZE for i in range(CALLS))),
        ("每个新键连续访问 4 次", tuple(i // 4 for i in range(CALLS))),
    )

    print(f"容量 {MAXSIZE}，每轮 {CALLS} 次调用，取 {REPEATS} 轮最短耗时")
    for label, inputs in workloads:
        custom_info, custom_time = measure(custom, inputs)
        standard_info, standard_time = measure(standard, inputs)
        assert custom_info == standard_info
        print(f"{label}，命中 {custom_info.hits} 次，未命中 {custom_info.misses} 次")
        print(f"  @cached + LRUCache   {custom_time * 1000:.3f} ms")
        print(f"  functools.lru_cache  {standard_time * 1000:.3f} ms")


if __name__ == "__main__":
    main()
