"""演示 format_exception() 如何控制回溯长度和异常链。"""

import sys
from pathlib import Path
from types import ModuleType


def parse_quantity(text):
    try:
        return int(text)
    except ValueError as cause:
        raise ValueError("第 2 行数量必须是整数") from cause


def main():
    from exceptiongroup import ExceptionGroup, format_exception

    try:
        parse_quantity("abc")
    except ValueError as error:
        group = ExceptionGroup("导入失败", [error, KeyError("sku")])
    else:
        return

    for limit, chain in [(0, True), (-1, True), (-1, False)]:
        print(f"limit={limit}, chain={chain}")
        text = "".join(format_exception(group, limit=limit, chain=chain))
        # 只显示脚本名，省略本机目录。
        for line in text.replace(__file__, Path(__file__).name).splitlines():
            print(line.rstrip())


if __name__ == "__main__":
    src = Path(__file__).resolve().parents[1] / "src"
    sys.path.insert(0, str(src))

    # 未构建的源码缺少 _version.py，仅在当前进程中补上版本信息。
    if not (src / "exceptiongroup" / "_version.py").is_file():
        version = ModuleType("exceptiongroup._version")
        version.version = "0+local"
        sys.modules[version.__name__] = version

    main()
