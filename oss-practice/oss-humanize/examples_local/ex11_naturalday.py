"""对比 naturalday 和 naturaldate 对相邻日期和远期日期的显示。"""

from __future__ import annotations

import datetime as dt

try:
    from humanize import naturaldate, naturalday
except ModuleNotFoundError as exc:
    if exc.name != "humanize._version":
        raise
    # 未构建的源码缺少版本模块，仅在本进程中补充它。
    import sys
    from types import ModuleType

    version = ModuleType("humanize._version")
    version.__version__ = "0+local"
    sys.modules[version.__name__] = version
    from humanize import naturaldate, naturalday


if __name__ == "__main__":
    today = dt.date.today()
    print("| 情形 | 日期 | naturalday | naturaldate |")
    print("| --- | --- | --- | --- |")
    for label, days in (("今天", 0), ("昨天", -1), ("明天", 1), ("365 天后", 365)):
        date = today + dt.timedelta(days=days)
        print(f"| {label} | {date} | {naturalday(date)} | {naturaldate(date)} |")
