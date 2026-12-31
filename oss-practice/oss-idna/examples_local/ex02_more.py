"""对比默认编码与启用 UTS #46 兼容映射后的编码。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入 idna。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import idna


def main() -> None:
    domain = "ＥＸＡＭＰＬＥ。测试"
    print("原始域名", domain)

    try:
        idna.encode(domain)
    except idna.InvalidCodepoint as error:
        print("默认编码失败", error.code)
    else:
        raise AssertionError("默认编码应拒绝全角字母")

    mapped = idna.uts46_remap(domain, std3_rules=True)
    encoded = idna.encode(domain, uts46=True, std3_rules=True)
    print("映射结果", mapped)
    print("启用映射后的编码", encoded)

    assert mapped == "example.测试"
    assert encoded == idna.encode(mapped)
    assert idna.decode(encoded) == mapped


if __name__ == "__main__":
    main()
