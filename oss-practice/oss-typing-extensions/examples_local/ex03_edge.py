"""演示 TypedDict 的空字段、特殊键名和互斥参数。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from typing_extensions import TypedDict, get_type_hints


# 显式传入空字典，定义没有字段的类型。
Empty = TypedDict("Empty", {})

# 函数式写法允许用 Python 关键字和含连字符的字符串作为键。
Element = TypedDict("Element", {"class": str, "data-count": int})


if __name__ == "__main__":
    empty = Empty()
    assert empty == {} and get_type_hints(Empty) == {}
    print("空字典", empty)

    element: Element = {"class": "badge", "data-count": 3}
    assert get_type_hints(Element) == {"class": str, "data-count": int}
    print("特殊键名", element)

    # 故意在定义类型时传入互斥参数，验证库会拒绝这组配置。
    try:
        Invalid = TypedDict("Invalid", {}, closed=True, extra_items=int)
    except TypeError as exc:
        assert "closed" in str(exc) and "extra_items" in str(exc)
        print("参数冲突", type(exc).__name__, exc)
    else:
        raise AssertionError("预期同时指定 closed 和 extra_items 会触发 TypeError")
