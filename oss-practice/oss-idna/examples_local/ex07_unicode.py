"""用带声调的拼音和汉字演示 Unicode 规范化与域名转换。"""

import sys
import unicodedata
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入 idna。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import idna


def main() -> None:
    # “茶”的拼音中，á 可以写成一个码点，也可以拆成 a 和组合重音符。
    decomposed = "cha\u0301.茶.test"
    composed = unicodedata.normalize("NFC", decomposed)
    for form, domain in (("NFD", decomposed), ("NFC", composed)):
        pinyin = domain.split(".")[0]
        print(form, pinyin, " ".join(f"U+{ord(ch):04X}" for ch in pinyin))

    try:
        idna.encode(decomposed)
    except idna.IDNAError as error:
        print("直接编码 NFD 失败", error.code)
        assert error.code == "not_nfc"
    else:
        raise AssertionError("默认编码应拒绝未规范化为 NFC 的标签")

    encoded = idna.encode(composed)
    decoded = idna.decode(encoded)
    print("NFC 编码", encoded)
    print("解码结果", decoded)
    assert decoded == composed == "chá.茶.test"
    assert idna.encode(decomposed, uts46=True) == encoded


if __name__ == "__main__":
    main()
