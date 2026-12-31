"""演示 WheelFile 对空文件、特殊字符路径及异常归档的处理。"""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from wheel.wheelfile import WheelError, WheelFile

    with TemporaryDirectory() as directory:
        root = Path(directory)
        path = root / "demo-1.0-py3-none-any.whl"
        # RECORD 使用 CSV 格式，路径中的英文逗号需要被正确保留。
        special = "demo/说明, 第 1 版.txt"
        with WheelFile(path, "w") as wheel:
            wheel.writestr("demo/__init__.py", b"")
            wheel.writestr(special, "你好，wheel！")
            wheel.writestr(
                f"{wheel.dist_info_path}/METADATA",
                "Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n\n",
            )
            wheel.writestr(
                f"{wheel.dist_info_path}/WHEEL",
                "Wheel-Version: 1.0\nGenerator: ex03_edge\n"
                "Root-Is-Purelib: true\nTag: py3-none-any\n\n",
            )

        with WheelFile(path) as wheel:
            data = wheel.read("demo/__init__.py")
            text = wheel.read(special).decode("utf-8")
            assert data == b""
            assert text == "你好，wheel！"
            print(f"demo/__init__.py 占 {len(data)} 字节")
            print(f"{special} 的内容为 {text}")

        # 完全不写入成员时，关闭归档不会生成 RECORD。
        empty = root / "empty-1.0-py3-none-any.whl"
        with WheelFile(empty, "w"):
            pass

        for invalid, expected in [
            (empty, "Missing empty-1.0.dist-info/RECORD file"),
            (root / "demo.whl", "Bad wheel filename 'demo.whl'"),
        ]:
            try:
                with WheelFile(invalid):
                    raise AssertionError(f"意外打开了 {invalid.name}")
            except WheelError as error:
                assert str(error) == expected
                print(f"WheelError: {error}")


if __name__ == "__main__":
    main()
