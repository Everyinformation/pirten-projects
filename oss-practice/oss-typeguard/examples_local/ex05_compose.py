"""逐行校验模拟的 CSV 任务报告，统计通过和失败的任务数。"""

import csv
import sys
from collections import Counter
from io import StringIO
from pathlib import Path
from typing import Literal, TypedDict

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from typeguard import TypeCheckError, check_type


class TaskResult(TypedDict):
    task: str
    status: Literal["passed", "failed"]


def count_results(csv_text: str) -> Counter[str]:
    counts: Counter[str] = Counter()
    reader = csv.DictReader(StringIO(csv_text, newline=""))
    for row in reader:
        try:
            result = check_type(row, TaskResult)
        except TypeCheckError as exc:
            print(f"跳过第 {reader.line_num} 行 {row!r}")
            print(f"  TypeCheckError: {exc}")
            continue

        counts[result["status"]] += 1

    return counts


def main() -> None:
    report = """task,status
build,passed
"lint, docs",failed
tests,unknown
package,passed
"""
    counts = count_results(report)
    print(
        f"有效记录 {counts.total()} 条，"
        f"通过 {counts['passed']} 条，失败 {counts['failed']} 条。"
    )


if __name__ == "__main__":
    main()
