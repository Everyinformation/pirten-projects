"""演示 naturaltime 如何描述相对现在的过去和未来时间。"""

from __future__ import annotations

import datetime as dt

try:
    from humanize import naturaltime
except ModuleNotFoundError as exc:
    if exc.name != "humanize._version":
        raise
    # 未构建的源码缺少版本模块，仅在本进程中补充它。
    import sys
    from types import ModuleType

    version = ModuleType("humanize._version")
    version.__version__ = "0+local"
    sys.modules[version.__name__] = version
    from humanize import naturaltime


if __name__ == "__main__":
    now = dt.datetime.now()
    for delta in (dt.timedelta(minutes=5), dt.timedelta(hours=1)):
        past = now - delta
        future = now + delta
        print(f"now - {delta} → {naturaltime(past, when=now)!r}")
        print(f"now + {delta} → {naturaltime(future, when=now)!r}")
