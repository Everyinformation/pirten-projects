"""演示 apnumber 对 0 到 12 的英文拼写和数字显示。"""

from __future__ import annotations

try:
    from humanize import apnumber
except ModuleNotFoundError as exc:
    if exc.name != "humanize._version":
        raise
    # 未构建的源码缺少版本模块，仅在本进程中补充它。
    import sys
    from types import ModuleType

    version = ModuleType("humanize._version")
    version.__version__ = "0+local"
    sys.modules[version.__name__] = version
    from humanize import apnumber


if __name__ == "__main__":
    for number in range(13):
        print(f"{number} → {apnumber(number)!r}")
