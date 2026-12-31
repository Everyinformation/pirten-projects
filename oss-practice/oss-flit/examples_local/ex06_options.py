"""演示 Flit 的自定义导入名与包外数据目录。"""

import os
import sys
from email.parser import BytesParser
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


CONFIG = """\
[build-system]
requires = ["flit_core >=4,<5"]
build-backend = "flit_core.buildapi"

[project]
name = "monthly-reports"
version = "0.1.0"
description = "Monthly report tools"
requires-python = ">=3.8"

# 发行名与导入名不同，源码位于 src/demo_tools/reports.py。
[tool.flit.module]
name = "demo_tools.reports"

# 将 assets 下的文件按相对路径放入 wheel 的数据目录。
[tool.flit.external-data]
directory = "assets"
"""


def main():
    core_root = Path(__file__).resolve().parents[1] / "flit_core"
    sys.path.insert(0, str(core_root))
    from flit_core import buildapi

    if Path(buildapi.__file__).resolve() != core_root / "flit_core" / "buildapi.py":
        raise RuntimeError("未加载本仓库的 flit_core.buildapi")

    with TemporaryDirectory() as tmp:
        project = Path(tmp)
        (project / "pyproject.toml").write_text(CONFIG, encoding="utf-8")
        module = project / "src/demo_tools/reports.py"
        module.parent.mkdir(parents=True)
        module.write_text('"""Monthly reports."""\n', encoding="utf-8")
        template = project / "assets/share/monthly-reports/template.csv"
        template.parent.mkdir(parents=True)
        template.write_text("month,total\n", encoding="utf-8")

        original_dir = Path.cwd()
        try:
            os.chdir(project)
            Path("dist").mkdir()
            filename = buildapi.build_wheel("dist")
        finally:
            os.chdir(original_dir)

        with ZipFile(project / "dist" / filename) as wheel:
            (info,) = (p for p in wheel.namelist() if p.endswith(".dist-info/METADATA"))
            metadata = BytesParser().parsebytes(wheel.read(info))
            print("生成的 wheel:", filename)
            for field, expected in (
                ("Name", "monthly-reports"),
                ("Import-Name", "demo_tools.reports"),
                ("Import-Namespace", "demo_tools"),
            ):
                if metadata.get_all(field) != [expected]:
                    raise ValueError(f"{field} 与预期不符")
                print(f"{field}: {metadata[field]}")

            # 检查源码与模板在归档中的位置和内容。
            for source, path in (
                (module, "demo_tools/reports.py"),
                (template, "monthly_reports-0.1.0.data/data/share/monthly-reports/template.csv"),
            ):
                if wheel.read(path) != source.read_bytes():
                    raise ValueError(f"{path} 内容与原文件不一致")
                print(f"{source.relative_to(project).as_posix()} → {path}")


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    main()
