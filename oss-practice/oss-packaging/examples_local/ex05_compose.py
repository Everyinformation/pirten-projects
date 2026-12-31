"""用 tomllib 读取项目配置，用 packaging 筛选依赖，用 csv 输出结果。"""

import csv
import sys
import tomllib
from pathlib import Path


PYPROJECT = """
[project]
name = "demo-cli"
version = "1.0"
requires-python = ">=3.10"
dependencies = [
    "demo-core>=1.2",
    "tomli>=2; python_version < '3.11'",
    "colorama>=0.4; sys_platform == 'win32'",
]
"""

TARGETS = [
    ("3.9", "linux"),
    ("3.10", "linux"),
    ("3.11", "linux"),
    ("3.11", "win32"),
]


def main() -> None:
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

    from packaging.requirements import Requirement
    from packaging.specifiers import SpecifierSet

    project = tomllib.loads(PYPROJECT)["project"]
    supported = SpecifierSet(project["requires-python"])
    requirements = [Requirement(text) for text in project["dependencies"]]

    report = csv.writer(sys.stdout, lineterminator="\n")
    report.writerow(["Python", "平台", "符合版本要求", "适用依赖名"])
    for version, platform in TARGETS:
        if version not in supported:
            report.writerow([version, platform, "否", "跳过"])
            continue

        # 只使用配置中引用的两个目标环境字段，不依赖运行脚本的主机。
        target = {"python_version": version, "sys_platform": platform}
        names = [
            req.name
            for req in requirements
            if req.marker is None or req.marker.evaluate_prepared(target)
        ]
        report.writerow([version, platform, "是", ", ".join(names)])


if __name__ == "__main__":
    main()
