"""根据变更路径预览 Hatch 测试计划。仅打印命令，不读取文件或运行测试。"""

import argparse
import sys
from pathlib import Path, PurePosixPath

PYTHONS = ("3.11", "3.12")
SUITES = ("unit", "integration")


def affected_suites(paths: list[str]) -> set[str]:
    """文档可跳过，测试文件按目录选择，其余变更保守地覆盖全部测试。"""
    suites = set()
    for raw_path in paths:
        path = PurePosixPath(raw_path)
        if ".." in path.parts:
            return set(SUITES)
        if path == PurePosixPath("README.md") or path.is_relative_to("docs"):
            continue
        if len(path.parts) >= 3 and path.parts[0] == "tests" and path.parts[1] in SUITES:
            suites.add(path.parts[1])
        else:
            return set(SUITES)
    return suites


def main() -> None:
    src = Path(__file__).resolve().parents[1] / "src"
    sys.path.insert(0, str(src))
    from hatch.utils.runner import parse_matrix_variables, select_environments

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python", choices=PYTHONS, help="只计划指定 Python 版本的测试")
    parser.add_argument(
        "paths", nargs="*", default=["README.md", "tests/unit/test_total.py"], help="相对于项目根目录的变更路径"
    )
    args = parser.parse_args()
    print(f"变更文件：{'、'.join(args.paths)}")
    suites = affected_suites(args.paths)
    if not suites:
        # 空的 suite= 会匹配所有测试套件，因此在这里直接结束。
        print("仅文档变更，跳过测试。")
        return

    environments = {
        f"test.py{version}-{suite}": {"python": version, "suite": suite}
        for version in PYTHONS
        for suite in SUITES
    }
    specs = [f"suite={','.join(sorted(suites))}"]
    if args.python:
        specs.append(f"py={args.python}")
    selected = select_environments(environments, parse_matrix_variables(tuple(specs)), {})

    print(f"计划执行 {len(selected)} 项测试（仅预览）")
    for name in selected:
        suite = environments[name]["suite"]
        print(f"hatch run {name}:pytest tests/{suite}")


if __name__ == "__main__":
    main()
