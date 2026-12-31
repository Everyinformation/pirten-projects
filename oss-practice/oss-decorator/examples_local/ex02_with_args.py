"""用 repeat(n) 创建一个按指定次数重复调用函数的装饰器。"""

import sys
from itertools import count
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 decorator.py。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from decorator import decorator


def repeat(n):
    """重复调用 n 次，按调用顺序返回每次的结果。"""
    if type(n) is not int or n < 1:
        raise ValueError("n 必须是正整数")

    @decorator
    def repeated(func, *args, **kwargs):
        return [func(*args, **kwargs) for _ in range(n)]

    return repeated


@repeat(3)
def next_ticket(numbers, *, prefix="A"):
    return f"{prefix}{next(numbers)}"


if __name__ == "__main__":
    numbers = count(1)
    tickets = next_ticket(numbers, prefix="B")
    following = next(numbers)

    assert tickets == ["B1", "B2", "B3"]
    assert following == 4
    print(f"重复取号的结果  {tickets}")
    print(f"下一个序号  {following}")
