"""用 decorator.decorate 缓存计算结果并统计命中次数。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 decorator.py。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from decorator import decorate


def memoize(func):
    """为每个函数维护独立的内存缓存，要求参数值可哈希。"""
    cache = {}

    def lookup(original, /, *args, **kwargs):
        # decorate 已按原签名绑定参数并补齐默认值。
        key = (args, tuple(sorted(kwargs.items())))
        if key in cache:
            wrapped.hits += 1
            return cache[key]

        wrapped.misses += 1
        result = original(*args, **kwargs)
        cache[key] = result
        return result

    wrapped = decorate(func, lookup)
    wrapped.hits = wrapped.misses = 0
    return wrapped


@memoize
def power(base, *, exponent=2):
    print(f"[实际计算] {base} ** {exponent}")
    return base ** exponent


if __name__ == "__main__":
    results = [
        power(3),
        power(base=3, exponent=2),
        power(3, exponent=3),
        power(3),
    ]
    print(f"四次调用的结果  {results}")
    print(f"命中 {power.hits} 次，未命中 {power.misses} 次")

    assert results == [9, 9, 27, 9]
    assert (power.hits, power.misses) == (2, 2)
