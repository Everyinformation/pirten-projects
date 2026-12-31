"""把配置项中的二维或三维坐标解析成整数列表。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 pyparsing。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pyparsing as pp


coordinates = pp.DelimitedList(
    pp.common.signed_integer, min=2, max=3, allow_trailing_delim=True
)
entry = pp.Word(pp.alphas)("key") + pp.Suppress("=") + coordinates("coords")


def main():
    for text in ("point = 007, 12", "offset = -3, 4, 5,"):
        result = entry.parse_string(text, parse_all=True)
        print(text, "->", result.as_dict())


if __name__ == "__main__":
    main()
