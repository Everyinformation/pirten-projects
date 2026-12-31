"""用计时装饰器演示函数名和签名的保留。"""

import sys
from inspect import signature
from pathlib import Path
from time import perf_counter

# 直接运行脚本时，优先导入项目根目录下的 decorator.py。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from decorator import decorator


@decorator
def timed(func, *args, **kwargs):
    start = perf_counter()
    try:
        return func(*args, **kwargs)
    finally:
        elapsed_ms = (perf_counter() - start) * 1000
        print(f"[计时] {func.__name__} 耗时 {elapsed_ms:.3f} ms")


@timed
def sum_to(n, *, start=1):
    return sum(range(start, n + 1))


if __name__ == "__main__":
    original = sum_to.__wrapped__
    print(f"装饰前  __name__={original.__name__}  签名={signature(original)}")
    print(f"装饰后  __name__={sum_to.__name__}  签名={signature(sum_to)}")
    assert sum_to.__name__ == original.__name__
    assert signature(sum_to) == signature(original)

    result = sum_to(100_000)
    assert result == 5_000_050_000
    print(f"求和结果  {result}")
