"""解析中英文混排的商品名、全角数字和中英文标点。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 pyparsing。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pyparsing as pp


han = pp.unicode.Chinese.alphas
chinese_word = pp.Word(han)
product = pp.Word(han + pp.alphas, han + pp.alphanums)
quantity = pp.Regex(r"\d+").set_parse_action(pp.token_map(int))
item = pp.Group(
    product("商品")
    + pp.Suppress(pp.one_of(": ："))
    + quantity("数量")
    + chinese_word("单位")
)
inventory = pp.DelimitedList(item, delim=pp.one_of(", ，"))


def main():
    word = "复印纸"
    print(f"Word(pp.alphas) 匹配 {word!r} -> {pp.Word(pp.alphas).matches(word)}")
    print(f"Word(pp.unicode.Chinese.alphas) 匹配 {word!r} -> {chinese_word.matches(word)}")

    text = "A4复印纸：１２包，中性笔: 8支, 文件夹：３个"
    print(f"输入 {text!r}")
    for row in inventory.parse_string(text, parse_all=True):
        print(row.as_dict())


if __name__ == "__main__":
    main()
