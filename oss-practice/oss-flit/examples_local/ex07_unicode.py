"""用本地 flit_core 验证 wheel 中的中文元数据、文件名和 UTF-8 内容。"""

import csv
import os
import sys
from email.parser import Parser
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


CONFIG = """\
[build-system]
requires = ["flit_core >=4,<5"]
build-backend = "flit_core.buildapi"

[project]
name = "hello-zh"
version = "0.1.0"
requires-python = ">=3.8"
dynamic = ["description"]
readme = "说明.md"
"""


def main():
    core_root = Path(__file__).resolve().parents[1] / "flit_core"
    sys.path.insert(0, str(core_root))
    try:
        from flit_core import buildapi
    finally:
        sys.path.pop(0)
    if Path(buildapi.__file__).resolve() != core_root / "flit_core" / "buildapi.py":
        raise RuntimeError("未加载本仓库的 flit_core.buildapi")

    summary = "中文问候工具"
    readme = "支持中文、带重音的 café 和表情符号。"
    resource = "hello_zh/资源/问候.txt"
    greeting = "你好，世界！🌏"

    with TemporaryDirectory() as tmp:
        project = Path(tmp)
        (project / resource).parent.mkdir(parents=True)
        (project / resource).write_text(greeting, encoding="utf-8")
        (project / "hello_zh/__init__.py").write_text(f'"""{summary}"""\n', encoding="utf-8")
        (project / "说明.md").write_text(readme, encoding="utf-8")
        (project / "pyproject.toml").write_text(CONFIG, encoding="utf-8")

        original_dir = Path.cwd()
        try:
            os.chdir(project)
            Path("dist").mkdir()
            filename = buildapi.build_wheel("dist")
        finally:
            os.chdir(original_dir)

        with ZipFile(project / "dist" / filename) as wheel:
            info = "hello_zh-0.1.0.dist-info"
            # 先按 UTF-8 解码，再分别读取摘要和 README 正文。
            metadata = Parser().parsestr(wheel.read(f"{info}/METADATA").decode("utf-8"))
            body = metadata.get_payload().rstrip("\n")
            if metadata["Summary"] != summary or body != readme:
                raise ValueError("摘要或 README 正文与原文不一致")

            # RECORD 的大小列记录字节数，中文和表情符号通常占多个字节。
            data = wheel.read(resource)
            text = data.decode("utf-8")
            record = wheel.read(f"{info}/RECORD").decode("utf-8")
            sizes = {path: size for path, _, size in csv.reader(StringIO(record))}
            if text != greeting or int(sizes[resource]) != len(data):
                raise ValueError("问候文件的内容或字节数不匹配")

            print("生成的 wheel:", filename)
            print("摘要:", metadata["Summary"])
            print("README:", body)
            print(f"{resource} → {text}")
            print(f"{len(text)} 个字符，UTF-8 编码后 {len(data)} 字节，RECORD 记录 {sizes[resource]} 字节")


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    main()
