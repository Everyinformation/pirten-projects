"""预览 hatch new 如何从项目名生成默认目录名和 Python 包名。"""

import sys
from pathlib import Path


def main() -> None:
    # 优先使用本仓库的 src/hatch。
    src = Path(__file__).resolve().parents[1] / "src"
    sys.path.insert(0, str(src))
    from hatch.project.core import Project

    name = "My Demo_Lib"
    directory = Project.canonicalize_name(name, strict=False)
    package = directory.replace("-", "_")

    print(f"项目名：{name}")
    print(f"默认目录名：{directory}")
    print(f"Python 包名：{package}")


if __name__ == "__main__":
    main()
