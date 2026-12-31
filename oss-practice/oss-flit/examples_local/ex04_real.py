"""用本地 flit_core 打包并试运行一个 Markdown 待办统计工具。"""

import os
import sys
from contextlib import redirect_stdout
from importlib.metadata import distributions
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory


CONFIG = """\
[build-system]
requires = ["flit_core >=3.11,<5"]
build-backend = "flit_core.buildapi"

[project]
name = "todo-report"
version = "0.1.0"
description = "Summarize Markdown checklists."
requires-python = ">=3.8"

[project.scripts]
todo-report = "todo_report:main"
"""

# 这个模块会被打进 wheel。命令行参数是一个或多个清单文件。
APP = r'''import argparse
import re
from pathlib import Path


def main(argv=None):
    parser = argparse.ArgumentParser(description="统计 Markdown 清单的完成进度")
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args(argv)

    total = completed = 0
    for path in args.files:
        text = path.read_text(encoding="utf-8")
        marks = re.findall(r"^[ \t]*[-*+] \[([ xX])\] ", text, re.MULTILINE)
        done = sum(mark != " " for mark in marks)
        print(f"{path.name} 已完成 {done}/{len(marks)}")
        total += len(marks)
        completed += done
    print(f"合计已完成 {completed}/{total}，待办 {total - completed} 项")
'''


def main():
    core_root = Path(__file__).resolve().parents[1] / "flit_core"
    sys.path.insert(0, str(core_root))
    from flit_core import buildapi

    if Path(buildapi.__file__).resolve() != core_root / "flit_core" / "buildapi.py":
        raise RuntimeError("未加载本仓库的 flit_core.buildapi")

    with TemporaryDirectory() as tmp:
        project = Path(tmp)
        (project / "src").mkdir()
        (project / "src" / "todo_report.py").write_text(APP, encoding="utf-8")
        (project / "pyproject.toml").write_text(CONFIG, encoding="utf-8")
        dist = project / "dist"
        dist.mkdir()
        original_dir = Path.cwd()
        try:
            os.chdir(project)
            wheel = dist / buildapi.build_wheel("dist")
        finally:
            os.chdir(original_dir)

        docs = project / "docs.md"
        docs.write_text("# 文档\n- [x] 写快速入门\n- [ ] 校对示例\n", encoding="utf-8")
        release = project / "release.md"
        release.write_text(
            "# 发布\n- 版本说明\n- [X] 跑测试\n- [x] 更新日志\n- [ ] 构建发行包\n",
            encoding="utf-8",
        )

        # 从 wheel 的元数据找到命令入口，直接加载纯 Python 模块，无需安装。
        (package,) = distributions(path=[str(wheel)])
        (entry,) = (
            ep for ep in package.entry_points
            if ep.group == "console_scripts" and ep.name == "todo-report"
        )
        print("生成的 wheel:", wheel.name)
        print(f"命令入口 {entry.name} → {entry.value}")
        sys.path.insert(0, str(wheel))
        try:
            run = entry.load()
            if Path(sys.modules[run.__module__].__file__).parent != wheel:
                raise RuntimeError("命令模块未从刚构建的 wheel 加载")
            output = StringIO()
            with redirect_stdout(output):
                run([str(docs), str(release)])
        finally:
            sys.path.pop(0)

        report = output.getvalue()
        print(report, end="")
        if report.splitlines() != [
            "docs.md 已完成 1/2",
            "release.md 已完成 2/3",
            "合计已完成 3/5，待办 2 项",
        ]:
            raise AssertionError("清单统计结果与示例数据不符")


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    main()
