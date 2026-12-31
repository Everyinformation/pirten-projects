"""验证异常组对空序列、非法成员和 KeyboardInterrupt 的处理。"""

import sys
from pathlib import Path
from types import ModuleType


def main():
    from exceptiongroup import BaseExceptionGroup, ExceptionGroup

    # 只构造 KeyboardInterrupt 实例，不触发中断。
    mixed = [ValueError("数量无效"), KeyboardInterrupt()]
    invalid_cases = [
        ("空列表", [], ValueError),
        ("混入字符串", [ValueError("数量无效"), "错误提示"], ValueError),
        ("包含 KeyboardInterrupt", mixed, TypeError),
    ]
    for label, members, expected_error in invalid_cases:
        try:
            ExceptionGroup("导入失败", members)
        except expected_error as error:
            print(f"ExceptionGroup（{label}）→ {type(error).__name__}: {error}")
        else:
            raise AssertionError(f"{label} 应触发 {expected_error.__name__}")

    group = BaseExceptionGroup("导入中断", mixed)
    assert type(group) is BaseExceptionGroup
    assert group.exceptions == tuple(mixed)
    names = ", ".join(type(error).__name__ for error in group.exceptions)
    print(f"BaseExceptionGroup 接受的成员：{names}")


if __name__ == "__main__":
    src = Path(__file__).resolve().parents[1] / "src"
    sys.path.insert(0, str(src))

    # 未构建的源码缺少 _version.py，仅在当前进程中补上版本信息。
    if not (src / "exceptiongroup" / "_version.py").is_file():
        version = ModuleType("exceptiongroup._version")
        version.version = "0+local"
        sys.modules[version.__name__] = version

    main()
