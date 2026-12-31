"""对比 precisedelta 的最小显示单位和省略单位设置。"""

from __future__ import annotations

import datetime as dt

try:
    from humanize import precisedelta
except ModuleNotFoundError as exc:
    if exc.name != "humanize._version":
        raise
    # 未构建的源码缺少版本模块，仅在本进程中补充它。
    import sys
    from types import ModuleType

    version = ModuleType("humanize._version")
    version.__version__ = "0+local"
    sys.modules[version.__name__] = version
    from humanize import precisedelta


if __name__ == "__main__":
    delta = dt.timedelta(days=1, hours=2, minutes=3, seconds=30, milliseconds=123)
    print(f"{precisedelta(delta) = }")
    print(f"{precisedelta(delta, minimum_unit='minutes') = }")
    print(f"{precisedelta(delta, minimum_unit='milliseconds') = }")
    print(f"{precisedelta(delta, suppress=['days']) = }")
