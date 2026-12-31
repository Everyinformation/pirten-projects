"""验证装饰后的实例方法和类方法仍能收到正确的 self 和 cls。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 decorator.py。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from decorator import decorator


@decorator
def trace_binding(func, receiver, *args, **kwargs):
    if isinstance(receiver, type):
        print(f"{func.__qualname__} 收到的 cls 是 {receiver.__name__}")
    else:
        print(f"{func.__qualname__} 收到的 self 是 {type(receiver).__name__} 实例")
    return func(receiver, *args, **kwargs)


class Counter:
    def __init__(self):
        self.value = 0

    @trace_binding
    def add(self, step=1):
        self.value += step
        return self

    @classmethod
    @trace_binding
    def get_class(cls):
        return cls


class SpecialCounter(Counter):
    pass


if __name__ == "__main__":
    counter = SpecialCounter()
    result = counter.add(step=3)
    assert result is counter
    assert counter.value == 3
    print(f"调用后 counter.value = {counter.value}")

    base = Counter.get_class()
    child = SpecialCounter.get_class()
    assert base is Counter
    assert child is SpecialCounter
