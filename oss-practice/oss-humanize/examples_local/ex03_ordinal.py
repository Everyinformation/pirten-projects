"""演示英文序数词的后缀规则。"""

from __future__ import annotations

try:
    from humanize import ordinal
except ModuleNotFoundError as exc:
    if exc.name != "humanize._version":
        raise
    # 未构建的源码缺少版本模块，仅在本进程中补充它。
    import sys
    from types import ModuleType

    version = ModuleType("humanize._version")
    version.__version__ = "0+local"
    sys.modules[version.__name__] = version
    from humanize import ordinal


if __name__ == "__main__":
    for number in (*range(1, 14), 21, 22, 23, 101, 111):
        print(f"{number} → {ordinal(number)}")
