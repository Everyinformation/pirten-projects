"""提取中文标签，把全角字母和不同写法的重音字符统一后再去重。"""

import sys
from pathlib import Path
from unicodedata import normalize


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from funcy import ldistinct, lmap, partial, re_all, str_join

    # 第二个 Café 的末尾由字母 e 和组合重音符 U+0301 构成。
    text = "【中文】【Ｐｙｔｈｏｎ】【Python】【Café】【Cafe\u0301】【中文】【阅读📚】"
    tags = re_all(r"【([^【】]+)】", text)
    raw_unique = ldistinct(tags)

    # NFKC 把全角英文字母转成半角，也会把 e 和 U+0301 合并为 é。
    normalized = lmap(partial(normalize, "NFKC"), tags)
    unique = ldistinct(normalized)

    assert len(tags) == 7 and len(raw_unique) == 6
    assert unique == ["中文", "Python", "Café", "阅读📚"]
    print("提取标签", str_join("、", tags))
    print("直接去重后", len(raw_unique), "个标签")
    print("先规范化再去重后", len(unique), "个标签")
    print("最终标签", str_join("、", unique))


if __name__ == "__main__":
    main()
