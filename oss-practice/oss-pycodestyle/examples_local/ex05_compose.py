"""在内存中检查 ZIP 包里的 Python 源码，输出 JSON 报告。"""

import json
import sys
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile


def demo_archive():
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.writestr("shop/__init__.py", "")
        archive.writestr("shop/cart.py", "total=20  \n")
        archive.writestr("shop/rates.py", "tax=0.05\n")
        archive.writestr("README.txt", "示例项目\n")
    buffer.seek(0)
    return buffer


def check_archive(buffer, guide):
    """按文件和诊断码汇总 ZIP 包中 UTF-8 源码的问题数。"""
    report = guide.init_report()
    by_file = {}
    with ZipFile(buffer) as archive:
        for entry in archive.infolist():
            if not entry.filename.endswith(".py"):
                continue
            source = archive.read(entry).decode("utf-8")
            lines = source.splitlines(keepends=True)
            by_file[entry.filename] = guide.input_file(entry.filename, lines)

    return {
        "by_file": by_file,
        "by_code": {code: report.counters[code] for code in report.messages},
        "total": report.total_errors,
    }


def main():
    # 使用项目根目录的 pycodestyle.py，跳过个人配置。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import pycodestyle
    pycodestyle.USER_CONFIG = None

    # 关闭逐条提示，让标准输出只包含 JSON。
    guide = pycodestyle.StyleGuide(quiet=True)
    with demo_archive() as buffer:
        summary = check_archive(buffer, guide)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
