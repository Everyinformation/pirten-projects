"""对比解析时的 lazy_normalize 和解析相对引用时的 strict 选项。"""

import sys
from pathlib import Path

# 优先导入本项目 src 目录下的 rfc3986。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rfc3986 import ParseResult, uri_reference


def main():
    base = "HTTPS://DOCS.EXAMPLE.ORG/guide/./start.html?q=%2f"
    print("基准 URI", base)
    for lazy in (True, False):
        result = ParseResult.from_string(base, lazy_normalize=lazy)
        print(f"lazy_normalize={lazy} -> {result.unsplit()}")

    # 这里故意只写方案名和路径，观察是否继承基准 URI 的主机和目录。
    ref = uri_reference("https:next.html")
    print("待解析的引用", ref.unsplit())
    for strict in (False, True):
        resolved = ref.resolve_with(base, strict=strict)
        print(f"strict={strict} -> {resolved.unsplit()}")


if __name__ == "__main__":
    main()
