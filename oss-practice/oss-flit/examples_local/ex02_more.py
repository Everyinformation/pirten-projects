"""用本仓库的 flit_core 构建 sdist，验证文档的包含和排除规则。"""

import os
import sys
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory


def main():
    core_root = Path(__file__).resolve().parents[1] / "flit_core"
    sys.path.insert(0, str(core_root))
    from flit_core import buildapi

    if Path(buildapi.__file__).resolve() != core_root / "flit_core" / "buildapi.py":
        raise RuntimeError("未加载本仓库的 flit_core.buildapi")

    with TemporaryDirectory() as tmp:
        project = Path(tmp)
        (project / "demo_pkg.py").write_text('"""A demo module."""\n', encoding="utf-8")
        docs = project / "docs"
        docs.mkdir()
        (docs / "guide.md").write_text("# Guide\n", encoding="utf-8")
        (docs / "draft.md").write_text("# Draft\n", encoding="utf-8")
        (project / "pyproject.toml").write_text(
            """\
[build-system]
requires = ["flit_core >=3.11,<5"]
build-backend = "flit_core.buildapi"

[project]
name = "demo-pkg"
version = "0.1.0"
description = "A source distribution example."

[tool.flit.sdist]
include = ["docs/"]
exclude = ["docs/draft*.md"]
""",
            encoding="utf-8",
        )

        original_dir = Path.cwd()
        try:
            os.chdir(project)
            sdist = buildapi.build_sdist(sdist_directory="dist")
        finally:
            os.chdir(original_dir)

        # 直接读取归档清单，检查排除规则是否优先于包含规则。
        with tarfile.open(project / "dist" / sdist, "r:gz") as archive:
            names = archive.getnames()
        print("生成的 sdist:", sdist)
        for name in names:
            print(" ", name)

        assert "demo_pkg-0.1.0/docs/guide.md" in names
        assert "demo_pkg-0.1.0/docs/draft.md" not in names
        print("验证通过，已收录 guide.md，已排除 draft.md。")


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    main()
