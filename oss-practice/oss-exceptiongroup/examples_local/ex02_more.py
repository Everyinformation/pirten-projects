"""用 catch() 将批量导入中的输入错误和文件错误分开处理。"""

import sys
from pathlib import Path
from types import ModuleType


def handle_input(group):
    print(f"输入错误（{len(group.exceptions)} 项）")
    for error in group.exceptions:
        print(f"- {type(error).__name__}: {error}")


def handle_file(group):
    print(f"文件错误（{len(group.exceptions)} 项）")
    for error in group.exceptions:
        print(f"- {type(error).__name__}: {error}")


def main():
    from exceptiongroup import ExceptionGroup, catch

    handlers = {
        (ValueError, TypeError): handle_input,
        OSError: handle_file,
    }
    with catch(handlers):
        raise ExceptionGroup(
            "批量导入失败",
            [
                ValueError("第 2 行数量不能为负数"),
                FileNotFoundError("找不到附件"),
                TypeError("第 3 行数量必须是整数"),
            ],
        )

    print("所有异常已处理，继续执行。")


if __name__ == "__main__":
    src = Path(__file__).resolve().parents[1] / "src"
    sys.path.insert(0, str(src))

    # 未构建的源码缺少 _version.py，仅在当前进程中补上版本信息。
    if not (src / "exceptiongroup" / "_version.py").is_file():
        version = ModuleType("exceptiongroup._version")
        version.version = "0+local"
        sys.modules[version.__name__] = version

    main()
