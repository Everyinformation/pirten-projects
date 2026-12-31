"""验证 intword 对负数、舍入进位和极大整数的处理。"""

from __future__ import annotations

try:
    from humanize import intword
except ModuleNotFoundError as exc:
    if exc.name != "humanize._version":
        raise
    # 未构建的源码缺少版本模块，仅在本进程中补充它。
    import sys
    from types import ModuleType

    version = ModuleType("humanize._version")
    version.__version__ = "0+local"
    sys.modules[version.__name__] = version
    from humanize import intword


if __name__ == "__main__":
    print(f"{intword(-999) = }")
    print(f"{intword(-1_000) = }")
    print(f"{intword(-999_999) = }")
    print(f"{intword(10**33) = }")
    print(f"{intword(10**36) = }")
    print(f"{intword(10**100) = }")
    print(f"{intword(-(10**101)) = }")

    # intword 会先尝试把输入转换为浮点数。
    try:
        print(f"{intword(10**400) = }")
    except OverflowError:
        print("intword(10**400) → OverflowError")
