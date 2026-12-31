"""用 WheelFile 和标准库提取 wheel 元数据，输出 JSON 摘要。"""

import json
import sys
from email import policy
from email.parser import BytesParser
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wheel.wheelfile import WheelFile


def summarize(path: Path) -> dict[str, object]:
    """直接从归档读取包信息和兼容性标签。"""
    parser = BytesParser(policy=policy.default)
    with WheelFile(path) as wheel:
        info = wheel.dist_info_path
        metadata = parser.parsebytes(wheel.read(f"{info}/METADATA"))
        settings = parser.parsebytes(wheel.read(f"{info}/WHEEL"))

    # 同一个字段可以出现多次，get_all() 会保留每一项。
    return {
        "name": metadata["Name"],
        "version": metadata["Version"],
        "summary": metadata["Summary"],
        "requires_python": metadata["Requires-Python"],
        "dependencies": metadata.get_all("Requires-Dist", []),
        "tags": settings.get_all("Tag", []),
    }


def main() -> None:
    with TemporaryDirectory() as directory:
        path = Path(directory) / "reportkit-1.0-py3-none-any.whl"
        with WheelFile(path, "w") as wheel:
            wheel.writestr("reportkit/__init__.py", '__version__ = "1.0"\n')
            wheel.writestr(
                f"{wheel.dist_info_path}/METADATA",
                "Metadata-Version: 2.1\n"
                "Name: reportkit\n"
                "Version: 1.0\n"
                "Summary: 生成月度报表\n"
                "Requires-Python: >=3.11\n"
                "Requires-Dist: tablekit>=2.0\n"
                "Requires-Dist: chartkit>=1.1\n\n",
            )
            wheel.writestr(
                f"{wheel.dist_info_path}/WHEEL",
                "Wheel-Version: 1.0\nGenerator: ex05_compose\n"
                "Root-Is-Purelib: true\nTag: py3-none-any\n\n",
            )

        print(json.dumps(summarize(path), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
