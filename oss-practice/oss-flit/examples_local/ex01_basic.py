"""用本仓库的 flit_core 为一个单文件模块构建 wheel。"""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


def main():
    # 仓库中的 flit_core 包位于 flit_core/flit_core/。
    core_root = Path(__file__).resolve().parents[1] / "flit_core"
    sys.path.insert(0, str(core_root))
    from flit_core import buildapi

    if Path(buildapi.__file__).resolve() != core_root / "flit_core" / "buildapi.py":
        raise RuntimeError("未加载本仓库的 flit_core.buildapi")

    with TemporaryDirectory() as tmp:
        project = Path(tmp)
        (project / "demo_pkg.py").write_text(
            '"""A minimal Python module."""\n__version__ = "0.1.0"\n',
            encoding="utf-8",
        )
        (project / "pyproject.toml").write_text(
            """\
[build-system]
requires = ["flit_core >=3.11,<5"]
build-backend = "flit_core.buildapi"

[project]
name = "demo-pkg"
requires-python = ">=3.8"
dynamic = ["version", "description"]
""",
            encoding="utf-8",
        )

        # 构建后端从当前工作目录读取 pyproject.toml。
        original_dir = Path.cwd()
        try:
            os.chdir(project)
            Path("dist").mkdir()
            wheel = buildapi.build_wheel("dist")
            print("生成的 wheel:", wheel)
            with ZipFile(Path("dist") / wheel) as archive:
                for name in archive.namelist():
                    print(" ", name)
        finally:
            os.chdir(original_dir)


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    main()
