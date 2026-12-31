"""演示 naturaldelta 如何将 timedelta 表示为从秒到年的时长。"""

from __future__ import annotations

import datetime as dt

try:
    from humanize import naturaldelta
except ModuleNotFoundError as exc:
    if exc.name != "humanize._version":
        raise
    # 未构建的源码缺少版本模块，仅在本进程中补充它。
    import sys
    from types import ModuleType

    version = ModuleType("humanize._version")
    version.__version__ = "0+local"
    sys.modules[version.__name__] = version
    from humanize import naturaldelta


if __name__ == "__main__":
    durations = (
        dt.timedelta(seconds=45),
        dt.timedelta(minutes=5),
        dt.timedelta(hours=1),
        dt.timedelta(days=3),
        dt.timedelta(days=61),
        dt.timedelta(days=365),
    )
    for delta in durations:
        print(f"{delta} → {naturaldelta(delta)!r}")
