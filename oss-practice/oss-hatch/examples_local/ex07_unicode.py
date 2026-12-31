"""预览 Hatch 如何展开中文脚本名和带空格的 Unicode 路径。"""

import shlex
import sys
from pathlib import Path

PYPROJECT = """
[tool.hatch.scripts]
"检查文档" = "python -m doctest"
"检查全部" = [
    '检查文档 "文档/快速入门 第一章.txt"',
    '检查文档 "文档/Café 示例.txt"',
]
"""


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "src"))
    from hatch.project.config import ProjectConfig
    from hatch.utils.toml import load_toml_data

    settings = load_toml_data(PYPROJECT)["tool"]["hatch"]
    scripts = ProjectConfig(root, settings).scripts
    commands = scripts["检查全部"]

    # 按 POSIX 规则检查每条命令的参数，不执行命令或访问示例路径。
    paths = ["文档/快速入门 第一章.txt", "文档/Café 示例.txt"]
    print("检查全部")
    for command, path in zip(commands, paths, strict=True):
        assert shlex.split(command) == ["python", "-m", "doctest", path]
        print(command)


if __name__ == "__main__":
    main()
