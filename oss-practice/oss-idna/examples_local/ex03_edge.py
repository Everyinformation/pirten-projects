"""用 idna.encode 检查域名的分隔符、特殊字符和标签长度边界。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入 idna。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import idna


def main() -> None:
    # 末尾的点表示 DNS 根，编码后仍然保留。
    dotted = idna.encode("example.test.")
    assert dotted == b"example.test."
    print("末尾带点", dotted)

    longest = idna.encode("a" * 63)
    assert longest == b"a" * 63
    print("单个标签编码成功", len(longest), "字节")

    # 每个案例分别捕获异常，避免一个无效输入中断后续示例。
    cases = [
        ("空域名", "", "empty_domain"),
        ("连续两个点", "a..test", "empty_label"),
        ("含下划线", "a_b.test", "disallowed_codepoint"),
        ("64 字节标签", "a" * 64, "label_too_long"),
    ]
    for description, domain, expected_code in cases:
        try:
            idna.encode(domain)
        except idna.IDNAError as error:
            print(description, type(error).__name__, error.code)
            assert error.code == expected_code
        else:
            raise AssertionError(f"{description} 应当编码失败")


if __name__ == "__main__":
    main()
