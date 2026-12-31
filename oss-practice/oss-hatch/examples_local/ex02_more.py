"""用 Hatch 的矩阵筛选逻辑选出指定 Python 版本的单元测试环境。"""

import sys
from pathlib import Path


def main() -> None:
    src = Path(__file__).resolve().parents[1] / "src"
    sys.path.insert(0, str(src))
    from hatch.utils.runner import parse_matrix_variables, select_environments

    # 用内存中的数据模拟已展开的矩阵，不创建或启动环境。
    environments = {
        f"test.py{version}-{suite}": {"python": version, "suite": suite}
        for version in ("3.10", "3.11", "3.12")
        for suite in ("unit", "integration")
    }
    include = parse_matrix_variables(("py=3.11,3.12",))
    exclude = parse_matrix_variables(("suite=integration",))
    selected = select_environments(environments, include, exclude)

    assert selected == ["test.py3.11-unit", "test.py3.12-unit"]
    print(f"候选环境数：{len(environments)}")
    print(f"选中环境数：{len(selected)}")
    for name in selected:
        print(name)


if __name__ == "__main__":
    main()
