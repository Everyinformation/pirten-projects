"""用 tomllib、Hatch 和 json 预览项目检查脚本（Python 3.11+）。"""

import json
import sys
import tomllib
from pathlib import Path

PYPROJECT = """
[tool.hatch.scripts]
style = ["ruff check src", "ruff format --check src"]
test = "python -m unittest"
verify = ["style", "test -v test_local"]
"""


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "src"))
    from hatch.project.config import ProjectConfig

    settings = tomllib.loads(PYPROJECT)["tool"]["hatch"]
    config = ProjectConfig(root, settings)

    # Hatch 展开脚本引用并转发参数。这里只输出命令，不执行它们。
    plan = {"script": "verify", "commands": config.scripts["verify"]}
    print(json.dumps(plan, indent=2))


if __name__ == "__main__":
    main()
