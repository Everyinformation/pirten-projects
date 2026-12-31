"""观察空输入、引号内的特殊字符和格式错误如何影响解析。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 pyparsing。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pyparsing as pp


key = pp.Word(pp.alphas).set_name("key")
value = pp.QuotedString('"', esc_quote='""').set_name("quoted value")
entry = key("key") + pp.Suppress("=") + value("value")
entry.ignore(pp.python_style_comment)


def main():
    cases = (
        "",
        "   ",
        'tag = ""',
        'tag = "蓝色, #1 = A" # 注释',
        'tag = "say ""hi"""',
        "tag =",
        'tag = "unfinished',
        'tag = "ok"\nextra',
    )
    for text in cases:
        try:
            result = entry.parse_string(text, parse_all=True)
        except pp.ParseException as exc:
            print(
                f"{text!r} -> ParseException（第 {exc.lineno} 行，第 {exc.col} 列）"
                f" {exc.msg}"
            )
        else:
            print(f"{text!r} -> {result.as_dict()}")


if __name__ == "__main__":
    main()
