"""用 idna 编码和解码一个中文域名。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入 idna。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import idna


def main() -> None:
    domain = "例子.测试"
    encoded = idna.encode(domain)
    decoded = idna.decode(encoded)

    print("原始域名", domain)
    print("编码结果", encoded)
    print("解码结果", decoded)
    assert decoded == domain


if __name__ == "__main__":
    main()
