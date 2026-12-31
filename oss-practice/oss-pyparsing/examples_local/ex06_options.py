"""对比扫描三位数字时，重叠匹配和匹配次数上限的效果。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 pyparsing。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pyparsing as pp


def show_matches(label, matches):
    spans = [(tokens[0], start, end) for tokens, start, end in matches]
    print(f"{label} -> {spans}")


def main():
    text = "12345-6789"
    triple = pp.Word(pp.nums, exact=3)
    print(f"输入 {text!r}")
    show_matches("默认扫描", triple.scan_string(text))
    show_matches("overlap=True", triple.scan_string(text, overlap=True))
    show_matches(
        "overlap=True, max_matches=2",
        triple.scan_string(text, overlap=True, max_matches=2),
    )


if __name__ == "__main__":
    main()
