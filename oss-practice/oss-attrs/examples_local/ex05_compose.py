"""用 attrs、json 和 datetime 从任务清单生成逾期报告。"""

import json
import sys
from datetime import date
from pathlib import Path

# 优先从本项目的 src 目录导入 attrs 和 attr。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from attrs import asdict, field, filters, frozen, validators


@frozen
class Task:
    title: str = field(converter=str.strip, validator=validators.min_len(1))
    due: date = field(converter=date.fromisoformat)
    done: bool = field(default=False, validator=validators.instance_of(bool))


def overdue_report(source: str, as_of: date) -> str:
    """返回截至指定日期已逾期且未完成的任务，截止当天不算逾期。"""
    report = []
    for row in json.loads(source):
        task = Task(**row)
        if task.done or task.due >= as_of:
            continue

        entry = asdict(task, filter=filters.exclude("done"))
        entry["days_overdue"] = (as_of - task.due).days
        report.append(entry)

    # asdict 保留了 date 对象，交给 json 编码时再转回日期字符串。
    return json.dumps(
        report, default=date.isoformat, ensure_ascii=False, indent=2
    )


if __name__ == "__main__":
    # 虚构任务和固定统计日期，方便复现输出。
    tasks = """
    [
      {"title": "盘点库存", "due": "2026-04-07"},
      {"title": "核对订单", "due": "2026-04-08", "done": true},
      {"title": "补充包装袋", "due": "2026-04-09", "done": false},
      {"title": "更新价签", "due": "2026-04-10"}
    ]
    """
    print(overdue_report(tasks, date(2026, 4, 10)))
