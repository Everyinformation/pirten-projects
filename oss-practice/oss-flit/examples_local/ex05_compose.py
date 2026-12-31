"""用本地 flit_core 构建 wheel，再用标准库核对 RECORD 清单。"""

import csv
import hashlib
import os
import sys
from base64 import urlsafe_b64encode
from io import TextIOWrapper
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


def check_record(wheel):
    with ZipFile(wheel) as archive:
        names = archive.namelist()
        (record,) = (name for name in names if name.endswith(".dist-info/RECORD"))
        with TextIOWrapper(archive.open(record), encoding="utf-8", newline="") as stream:
            rows = list(csv.reader(stream))

        paths = [row[0] for row in rows]
        if sorted(paths) != sorted(names) or len(set(paths)) != len(paths):
            raise ValueError("RECORD 与归档文件列表不一致或存在重复路径")

        for path, checksum, size in rows:
            if path == record:
                if checksum or size:
                    raise ValueError("RECORD 自身的摘要和大小应为空")
                continue

            data = archive.read(path)
            digest = hashlib.sha256(data).digest()
            # wheel 使用 URL 安全的 Base64 编码，并省略末尾的填充符。
            encoded = urlsafe_b64encode(digest).decode("ascii").rstrip("=")
            if checksum != "sha256=" + encoded or size != str(len(data)):
                raise ValueError(f"{path} 的摘要或大小不匹配")
            print(f"通过  {path}  {size} 字节")
        print(f"清单共 {len(rows)} 项，已核对 {len(rows) - 1} 个文件及 RECORD 自身的空字段。")


def main():
    core_root = Path(__file__).resolve().parents[1] / "flit_core"
    sys.path.insert(0, str(core_root))
    from flit_core import buildapi

    if Path(buildapi.__file__).resolve() != core_root / "flit_core" / "buildapi.py":
        raise RuntimeError("未加载本仓库的 flit_core.buildapi")

    with TemporaryDirectory() as tmp:
        project = Path(tmp)
        package = project / "demo_pkg"
        package.mkdir()
        (package / "__init__.py").write_bytes(b'"""Demo package."""\n')
        # 文件名含逗号，读取 RECORD 时需要正确处理 CSV 引号。
        (package / "prices,2026.csv").write_bytes(b"item,price\npen,3\n")
        (project / "pyproject.toml").write_text(
            """\
[build-system]
requires = ["flit_core >=3.11,<5"]
build-backend = "flit_core.buildapi"

[project]
name = "demo-pkg"
version = "0.1.0"
description = "Wheel manifest example"
requires-python = ">=3.8"
""",
            encoding="utf-8",
        )
        original_dir = Path.cwd()
        try:
            os.chdir(project)
            Path("dist").mkdir()
            filename = buildapi.build_wheel("dist")
        finally:
            os.chdir(original_dir)

        print("生成的 wheel:", filename)
        check_record(project / "dist" / filename)


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    main()
