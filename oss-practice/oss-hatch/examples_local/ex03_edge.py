"""验证 Hatch 矩阵筛选在空条件、无匹配和重复变量下的行为。"""

import sys
from pathlib import Path


def main() -> None:
    src = Path(__file__).resolve().parents[1] / "src"
    sys.path.insert(0, str(src))
    from hatch.utils.runner import parse_matrix_variables, select_environments

    environments = {
        "test.py3.11": {"python": "3.11"},
        "test.py3.12": {"python": "3.12"},
        "test.docs": {"suite": "docs"},
    }

    # 空条件保留全部环境。py= 仍要求环境中存在 python 变量。
    cases = [
        ("无筛选条件", (), ["test.py3.11", "test.py3.12", "test.docs"]),
        ("版本留空 py=", ("py=",), ["test.py3.11", "test.py3.12"]),
        ("无匹配版本 py=3.13", ("py=3.13",), []),
    ]
    for label, specs, expected in cases:
        selected = select_environments(environments, parse_matrix_variables(specs), {})
        assert selected == expected, (label, selected)
        print(f"{label}：{selected}")

    # py 是 python 的别名，两个写法会被识别为同一个变量。
    try:
        parse_matrix_variables(("py=3.11", "python=3.12"))
    except ValueError as error:
        assert error.args == ("python",)
        print(f"重复变量：{error!r}")
    else:
        raise AssertionError("重复变量应触发 ValueError")


if __name__ == "__main__":
    main()
