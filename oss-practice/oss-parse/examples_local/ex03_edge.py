"""演示空输入、字面花括号，以及日期不匹配和转换失败的区别。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 parse。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import parse


def main():
    empty = parse.parse("", "")
    missing = parse.parse("{}", "")
    assert empty.fixed == () and empty.named == {}
    assert missing is None
    print("空模板匹配空输入", empty)
    print("匿名字段匹配空输入", missing)

    # 双写花括号匹配原文中的单个花括号。
    wrapped = parse.parse("{{items={count:d}}}", "{items=12}")
    assert wrapped["count"] == 12
    print("花括号内的数量", wrapped["count"])

    template = "{day:%Y-%m-%d}"
    wrong_format = parse.parse(template, "2023/02/28")
    assert wrong_format is None
    print("日期分隔符不符", wrong_format)

    # 形式符合模板，但 2023 年没有 2 月 29 日。
    try:
        parse.parse(template, "2023-02-29")
    except ValueError as exc:
        print("日期不存在", type(exc).__name__)
    else:
        raise AssertionError("无效日期应触发 ValueError")


if __name__ == "__main__":
    main()
