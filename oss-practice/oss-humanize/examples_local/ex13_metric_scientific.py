"""对比 metric 和 scientific 中 precision 的含义。"""

from __future__ import annotations

try:
    from humanize import metric, scientific
except ModuleNotFoundError as exc:
    if exc.name != "humanize._version":
        raise
    # 未构建的源码缺少版本模块，仅在本进程中补充它。
    import sys
    from types import ModuleType

    version = ModuleType("humanize._version")
    version.__version__ = "0+local"
    sys.modules[version.__name__] = version
    from humanize import metric, scientific


if __name__ == "__main__":
    print(f"{metric(12_346, 'V') = }")
    print(f"{metric(12_346, 'V', precision=4) = }")
    print(f"{metric(0.00022, 'F') = }")
    print(f"{scientific(12_346) = }")
    print(f"{scientific(12_346, precision=4) = }")
    print(f"{scientific(0.00022) = }")
