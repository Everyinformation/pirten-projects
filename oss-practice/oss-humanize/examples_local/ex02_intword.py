"""演示 intword 的千、百万、十亿量级和小数精度。"""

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
    print(f"{intword(1_000) = }")
    print(f"{intword(1_234_567) = }")
    print(f"{intword(1_000_000_000) = }")
    print(f"{intword(1_234_567, format='%.2f') = }")
    print(f"{intword(1_234_567, format='%.3f') = }")
