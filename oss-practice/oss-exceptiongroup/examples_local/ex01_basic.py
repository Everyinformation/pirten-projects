"""将两个异常一起抛出，捕获整组后逐个查看。"""

import sys
from pathlib import Path
from types import ModuleType


def main():
    from exceptiongroup import ExceptionGroup

    try:
        raise ExceptionGroup(
            "批量导入失败",
            [ValueError("第 2 行数量无效"), OSError("无法读取附件")],
        )
    except ExceptionGroup as group:
        print(f"{group.message}（共 {len(group.exceptions)} 个异常）")
        for error in group.exceptions:
            print(f"- {type(error).__name__}: {error}")


if __name__ == "__main__":
    src = Path(__file__).resolve().parents[1] / "src"
    sys.path.insert(0, str(src))

    # 未构建的源码缺少 _version.py，仅在当前进程中补上版本信息。
    if not (src / "exceptiongroup" / "_version.py").is_file():
        version = ModuleType("exceptiongroup._version")
        version.version = "0+local"
        sys.modules[version.__name__] = version

    main()
