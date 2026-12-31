"""演示 natural_list 如何连接不同数量的元素。"""

from __future__ import annotations

try:
    from humanize import natural_list
except ModuleNotFoundError as exc:
    if exc.name != "humanize._version":
        raise
    # 未构建的源码缺少版本模块，仅在本进程中补充它。
    import sys
    from types import ModuleType

    version = ModuleType("humanize._version")
    version.__version__ = "0+local"
    sys.modules[version.__name__] = version
    from humanize import natural_list


if __name__ == "__main__":
    letters = ["A", "B", "C", "D", "E"]
    for count in (0, 1, 2, 3, 5):
        items = letters[:count]
        print(f"{items} → {natural_list(items)!r}")
