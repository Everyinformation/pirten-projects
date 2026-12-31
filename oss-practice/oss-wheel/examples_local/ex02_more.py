"""用 write_files() 将目录打包为不压缩的 wheel，再逐个检查成员。"""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_STORED


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from wheel.wheelfile import WheelFile

    with TemporaryDirectory() as directory:
        root = Path(directory) / "unpacked"
        # 输出文件放在待打包目录之外，避免把它自己打进去。
        path = Path(directory) / "demo-1.0-py3-none-any.whl"
        files = {
            "demo/__init__.py": '__version__ = "1.0"\n',
            "demo/data/greeting.txt": "你好，wheel！\n",
            "demo-1.0.dist-info/METADATA": (
                "Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n\n"
            ),
            "demo-1.0.dist-info/WHEEL": (
                "Wheel-Version: 1.0\nGenerator: ex02_more\n"
                "Root-Is-Purelib: true\nTag: py3-none-any\n\n"
            ),
        }
        for name, text in files.items():
            source = root / name
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_bytes(text.encode("utf-8"))

        with WheelFile(path, mode="w", compression=ZIP_STORED) as wheel:
            wheel.write_files(str(root))

        with WheelFile(path) as wheel:
            assert sorted(wheel.namelist()) == sorted([*files, wheel.record_path])
            print(path.name)
            for entry in wheel.infolist():
                assert entry.compress_type == ZIP_STORED
                print(f"  {entry.filename}  ZIP_STORED")

            for name, text in files.items():
                assert wheel.read(name).decode("utf-8") == text
            print(f"已验证 {len(files)} 个源文件的内容和 RECORD 哈希。")


if __name__ == "__main__":
    main()
