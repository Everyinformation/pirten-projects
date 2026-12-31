"""验证空输入、值中的分隔符和同一节内的重复键。"""

import sys
from pathlib import Path

# 直接运行示例时优先导入本项目的源码。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from iniconfig import IniConfig, ParseError


def main() -> None:
    empty = IniConfig.parse("empty.ini", data="")
    assert not empty.sections
    print(f"空输入的节数 = {len(empty.sections)}")

    # 只有第一个分隔符用于拆分键和值。
    data = """[display]
label: 温度=23°C 时间=08:30
"""
    label = IniConfig.parse("display.ini", data=data)["display"]["label"]
    assert label == "温度=23°C 时间=08:30"
    print(f"label = {label!r}")

    duplicate = """[display]
size = 12
size = 16
"""
    try:
        IniConfig.parse("duplicate.ini", data=duplicate)
    except ParseError as err:
        assert err.lineno == 2  # lineno 从 0 开始，错误信息显示第 3 行。
        assert err.msg == "duplicate name 'size'"
        print(f"捕获到 ParseError  {err}")
    else:
        raise AssertionError("同一节内的重复键应触发 ParseError")


if __name__ == "__main__":
    main()
