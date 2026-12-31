"""按扩展名统计目录中的文件数量和大小。"""

import argparse
import os
import stat
import sys
import unicodedata
from pathlib import Path


def warn(error):
    print(f"警告：已跳过无法访问的路径：{error}", file=sys.stderr)


def scan(directory):
    totals = {}
    for folder, _, filenames in os.walk(directory, onerror=warn):
        for name in filenames:
            path = Path(folder) / name
            try:
                info = path.lstat()
            except OSError as error:
                warn(error)
                continue
            if not stat.S_ISREG(info.st_mode):
                continue

            extension = path.suffix.lower() or "无扩展名"
            count, size = totals.get(extension, (0, 0))
            totals[extension] = count + 1, size + info.st_size
    return totals


def display_width(text):
    # 中文等全角字符通常占两个终端列。
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


def print_table(totals):
    rows = [("扩展名", "文件数量", "总大小（字节）")]
    total_count = total_size = 0
    for extension, (count, size) in sorted(totals.items()):
        rows.append((extension, str(count), str(size)))
        total_count += count
        total_size += size
    rows.append(("合计", str(total_count), str(total_size)))

    widths = [max(map(display_width, column)) for column in zip(*rows)]
    divider = "-+-".join("-" * width for width in widths)
    for index, row in enumerate(rows):
        if index == 1 or index == len(rows) - 1:
            print(divider)
        cells = []
        for column, (value, width) in enumerate(zip(row, widths)):
            padding = " " * (width - display_width(value))
            cells.append(value + padding if column == 0 else padding + value)
        print(" | ".join(cells))


def main():
    parser = argparse.ArgumentParser(
        description="递归统计各扩展名的文件数量和总大小（字节），跳过符号链接。",
        epilog="按最后一个扩展名分类，忽略大小写。例如 archive.tar.gz 计入 .gz。",
    )
    parser.add_argument(
        "directory", nargs="?", type=Path, default=Path("."),
        metavar="目录", help="要扫描的目录（默认为当前目录）",
    )
    args = parser.parse_args()
    if not args.directory.is_dir():
        parser.error(f"目录不存在或无法访问：{args.directory}")
    print_table(scan(args.directory))


if __name__ == "__main__":
    main()
