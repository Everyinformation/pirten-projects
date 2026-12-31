"""发布前检查 wheel 是否带齐运行所需的文件，并校验归档成员。"""

import argparse
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wheel.wheelfile import WheelError, WheelFile


def check_release(path: Path, required: list[str]) -> None:
    """检查项目指定的文件和基本元数据，再读完每个成员以校验哈希。"""
    with WheelFile(path) as wheel:
        expected = {
            *required,
            f"{wheel.dist_info_path}/METADATA",
            f"{wheel.dist_info_path}/WHEEL",
        }
        missing = expected.difference(wheel.namelist())
        if missing:
            raise WheelError("缺少必需文件 " + "、".join(sorted(missing)))

        for entry in wheel.infolist():
            if not entry.is_dir():
                with wheel.open(entry) as member:
                    while member.read(1024 * 1024):
                        pass  # 分块读到末尾，不必解压到磁盘。


def demo() -> None:
    module = "reportkit/__init__.py"
    template = "reportkit/templates/summary.txt"
    with TemporaryDirectory() as directory:
        path = Path(directory) / "reportkit-1.0-py3-none-any.whl"
        for include_template in (False, True):
            with WheelFile(path, "w") as wheel:
                wheel.writestr(module, '__version__ = "1.0"\n')
                if include_template:
                    wheel.writestr(template, "本月订单总数为 {count}。\n")
                wheel.writestr(
                    f"{wheel.dist_info_path}/METADATA",
                    "Metadata-Version: 2.1\nName: reportkit\nVersion: 1.0\n\n",
                )
                wheel.writestr(
                    f"{wheel.dist_info_path}/WHEEL",
                    "Wheel-Version: 1.0\nGenerator: ex04_real\n"
                    "Root-Is-Purelib: true\nTag: py3-none-any\n\n",
                )

            try:
                check_release(path, [module, template])
            except WheelError as error:
                if include_template or str(error) != f"缺少必需文件 {template}":
                    raise
                print(f"首次打包未通过检查，{error}")
            else:
                if not include_template:
                    raise AssertionError("未发现遗漏的模板")
                print(f"补齐模板后，{path.name} 通过检查。")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path, nargs="?", help="待检查的 .whl，省略时运行演示")
    parser.add_argument("required", nargs="*", help="归档内的必需文件路径")
    args = parser.parse_args()
    if args.wheel is None:
        demo()
        return 0

    try:
        check_release(args.wheel, args.required)
    except (WheelError, BadZipFile, OSError, ValueError) as error:
        print(f"检查失败，{error}", file=sys.stderr)
        return 1
    print(f"{args.wheel.name} 通过检查。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
