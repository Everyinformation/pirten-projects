"""检查空输入、特殊字符和记录缺少字段时的行为。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先加载项目根目录下的 toolz。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from toolz import first, pluck


def main():
    empty = list(pluck("标签", []))
    assert empty == []
    print("空输入提取结果", empty)
    try:
        first(empty)
    except StopIteration as exc:
        print("空列表取首项", type(exc).__name__)
    else:
        raise AssertionError("空列表取首项应抛出 StopIteration")

    rows = [{"标签": "纸\t笔\n✏"}, {}, {"标签": ""}, {"标签": None}]

    # pluck 按需读取，取到第二条记录时才会遇到缺失的键。
    labels = pluck("标签", rows)
    label = next(labels)
    assert label == "纸\t笔\n✏"
    print("首条标签", repr(label))
    try:
        next(labels)
    except KeyError as exc:
        assert exc.args == ("标签",)
        print("第二条记录缺键", type(exc).__name__, exc)
    else:
        raise AssertionError("缺少标签且未指定默认值时应抛出 KeyError")

    # 默认值只填补缺失的键，保留已有的空字符串和 None。
    filled = list(pluck("标签", rows, default="未标注"))
    assert filled == [label, "未标注", "", None]
    print("指定默认值后", filled)


if __name__ == "__main__":
    main()
