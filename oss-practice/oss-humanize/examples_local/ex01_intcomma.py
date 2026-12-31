"""演示 intcomma 的千位分组和小数位数。"""

from __future__ import annotations

try:
    from humanize import intcomma
except ModuleNotFoundError as exc:
    if exc.name != "humanize._version":
        raise
    # 未构建的源码缺少版本模块，仅在本进程中补充它。
    import sys
    from types import ModuleType

    version = ModuleType("humanize._version")
    version.__version__ = "0+local"
    sys.modules[version.__name__] = version
    from humanize import intcomma


if __name__ == "__main__":
    print(f"{intcomma(1_234_567) = }")
    print(f"{intcomma(-12_345) = }")
    print(f"{intcomma(12_345.678) = }")
    print(f"{intcomma(12_345.678, ndigits=2) = }")
    print(f"{intcomma(12_345.6, ndigits=2) = }")
