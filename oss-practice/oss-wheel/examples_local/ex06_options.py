"""为同一个 wheel 中的不同文件选择压缩方式和 Unix 权限。"""

import gzip
import stat
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wheel.wheelfile import WheelFile


def main() -> None:
    with TemporaryDirectory() as directory:
        path = Path(directory) / "reportkit-1.0-py3-none-any.whl"
        data_name = "reportkit/data/sample.csv.gz"
        csv_data = b"month,count\n01,12\n02,18\n"
        script = ZipInfo("reportkit-1.0.data/scripts/reportkit")
        script.create_system = 3  # Unix
        script.external_attr = (stat.S_IFREG | 0o755) << 16
        code = b'#!python\nfrom reportkit import main\nmain()\n'

        with WheelFile(path, "w", compression=ZIP_DEFLATED) as wheel:
            wheel.writestr(
                "reportkit/__init__.py", 'def main():\n    print("Report")\n'
            )
            # CSV 已用 gzip 压缩，单独为它关闭 ZIP 压缩。
            wheel.writestr(
                data_name, gzip.compress(csv_data, mtime=0), compress_type=ZIP_STORED
            )
            # 传入 ZipInfo 时，显式指定脚本使用的压缩方式。
            wheel.writestr(script, code, compress_type=ZIP_DEFLATED)
            wheel.writestr(
                f"{wheel.dist_info_path}/METADATA",
                "Metadata-Version: 2.1\nName: reportkit\nVersion: 1.0\n\n",
            )
            wheel.writestr(
                f"{wheel.dist_info_path}/WHEEL",
                "Wheel-Version: 1.0\nGenerator: ex06_options\n"
                "Root-Is-Purelib: true\nTag: py3-none-any\n\n",
            )

        with WheelFile(path) as wheel:
            methods = {ZIP_DEFLATED: "ZIP_DEFLATED", ZIP_STORED: "ZIP_STORED"}
            for name in ("reportkit/__init__.py", data_name, script.filename):
                entry = wheel.getinfo(name)
                expected = ZIP_STORED if name == data_name else ZIP_DEFLATED
                assert entry.compress_type == expected
                print(f"{name}  {methods[entry.compress_type]}")

            saved = wheel.getinfo(script.filename)
            mode = stat.S_IMODE(saved.external_attr >> 16)
            assert saved.create_system == 3 and mode == 0o755
            assert wheel.read(saved) == code
            assert gzip.decompress(wheel.read(data_name)) == csv_data
            print(f"脚本权限为 {mode:#o}，脚本和 CSV 内容校验通过。")


if __name__ == "__main__":
    main()
