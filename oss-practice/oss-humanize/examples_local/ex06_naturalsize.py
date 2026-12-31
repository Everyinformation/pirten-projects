"""对比 naturalsize 的十进制和二进制文件大小。"""

from __future__ import annotations

try:
    from humanize import naturalsize
except ModuleNotFoundError as exc:
    if exc.name != "humanize._version":
        raise
    # 未构建的源码缺少版本模块，仅在本进程中补充它。
    import sys
    from types import ModuleType

    version = ModuleType("humanize._version")
    version.__version__ = "0+local"
    sys.modules[version.__name__] = version
    from humanize import naturalsize


if __name__ == "__main__":
    sizes = (1, 512, 1000, 1024, 1000**2, 1024**2, 1000**3, 1024**3)
    print("| 字节数 | 默认 | binary=True |")
    print("| ---: | ---: | ---: |")
    for size in sizes:
        decimal = naturalsize(size)
        binary = naturalsize(size, binary=True)
        print(f"| {size:,} | {decimal} | {binary} |")
