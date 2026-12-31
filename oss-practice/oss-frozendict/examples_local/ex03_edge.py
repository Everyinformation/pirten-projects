"""演示空映射、特殊字符键和不可哈希的值。"""

import sys
from pathlib import Path

# 优先使用本项目的源码。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from frozendict import frozendict


def main():
    empty = frozendict()
    assert len(empty) == 0
    assert empty.get("missing", "未找到") == "未找到"
    print("空映射查询", empty.get("missing", "未找到"))

    try:
        empty.item(-1)
    except IndexError as exc:
        print("空映射取最后一项", type(exc).__name__)
    else:
        raise AssertionError("空映射没有最后一项")

    # 空字符串和带换行符的字符串都可以作为键。
    key = "第一行\n第二行"
    labels = frozendict({"": "空键", key: "多行键"})
    assert labels[""] == "空键" and labels[key] == "多行键"
    assert labels.item(-1) == (key, "多行键")
    print("空字符串键", labels[""])
    print("非空映射取最后一项", labels.item(-1))

    # 列表可以作为值，但会使整个映射无法计算哈希。
    config = frozendict(ports=[80, 443])
    assert config["ports"] == [80, 443]
    print("读取列表值", config["ports"])
    try:
        hash(config)
    except TypeError as exc:
        print("对含列表的映射求哈希", type(exc).__name__)
    else:
        raise AssertionError("含列表值的映射应当不可哈希")


if __name__ == "__main__":
    main()
