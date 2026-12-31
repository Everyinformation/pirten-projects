"""演示 fractional 将小数转换为分数或带分数。"""

from __future__ import annotations

try:
    from humanize import fractional
except ModuleNotFoundError as exc:
    if exc.name != "humanize._version":
        raise
    # 未构建的源码缺少版本模块，仅在本进程中补充它。
    import sys
    from types import ModuleType

    version = ModuleType("humanize._version")
    version.__version__ = "0+local"
    sys.modules[version.__name__] = version
    from humanize import fractional


if __name__ == "__main__":
    for number in (0.5, 1.5, 2.25, 0.333):
        print(f"{number} → {fractional(number)!r}")
