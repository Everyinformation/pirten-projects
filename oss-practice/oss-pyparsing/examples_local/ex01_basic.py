"""用 pyparsing 解析由字母键名和数字值组成的配置项。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 pyparsing。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pyparsing as pp


def main():
    key = pp.Word(pp.alphas)
    value = pp.Word(pp.nums)
    entry = key + "=" + value

    for text in ("size = 007", "size=007"):
        result = entry.parse_string(text, parse_all=True)
        print(text, "->", result.as_list())


if __name__ == "__main__":
    main()
