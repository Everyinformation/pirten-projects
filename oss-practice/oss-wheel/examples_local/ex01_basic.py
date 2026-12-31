"""用本仓库的 WheelFile 创建一个 wheel，再读回其中的模块。"""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def main() -> None:
    # 优先加载仓库中的 src/wheel。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from wheel.wheelfile import WheelFile

    with TemporaryDirectory() as directory:
        path = Path(directory) / "demo-1.0-py3-none-any.whl"
        with WheelFile(path, "w") as wheel:
            wheel.writestr("demo.py", 'message = "Hello, wheel!"\n')
            wheel.writestr(
                f"{wheel.dist_info_path}/METADATA",
                "Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n\n",
            )
            wheel.writestr(
                f"{wheel.dist_info_path}/WHEEL",
                "Wheel-Version: 1.0\nGenerator: ex01_basic\n"
                "Root-Is-Purelib: true\nTag: py3-none-any\n\n",
            )

        # 退出写入用的 with 块后，WheelFile 已自动生成 RECORD。
        with WheelFile(path) as wheel:
            print(path.name)
            for name in wheel.namelist():
                print(f"  {name}")
            print("读回 demo.py 的内容")
            print(wheel.read("demo.py").decode("utf-8"), end="")


if __name__ == "__main__":
    main()
