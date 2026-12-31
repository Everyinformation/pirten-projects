"""演示 strict 对域名分隔符的影响，以及 display 对解码错误的处理。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入 idna。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import idna


def main() -> None:
    domain = "例子。test"
    print("编码输入", domain)
    default = idna.encode(domain)
    print("默认编码", default)
    try:
        idna.encode(domain, strict=True)
    except idna.InvalidCodepoint as error:
        print("strict=True 编码失败", error.code)
        assert error.codepoint == ord("。")
    else:
        raise AssertionError("strict=True 时中文句号应被拒绝")

    # UTS #46 在拆分标签之前把中文句号映射为英文句点。
    mapped = idna.encode(domain, strict=True, uts46=True)
    print("strict=True, uts46=True", mapped)
    assert mapped == default == b"xn--fsqu00a.test"

    domain = "XN--.xn--fsqu00a.test"
    print("解码输入", domain)
    try:
        idna.decode(domain)
    except idna.IDNAError as error:
        print("默认解码失败", error.code)
        assert error.code == "invalid_alabel"
    else:
        raise AssertionError("默认解码应拒绝缺少 Punycode 内容的标签")

    # 展示时保留无法解码的标签，其余标签照常解码。
    displayed = idna.decode(domain, display=True)
    print("display=True", displayed)
    assert displayed == "xn--.例子.test"


if __name__ == "__main__":
    main()
