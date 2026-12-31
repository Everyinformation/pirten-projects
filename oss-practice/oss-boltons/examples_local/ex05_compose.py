"""用 csv、PriorityQueue 和 datetime 生成文具店的早班任务表。"""

import csv
import sys
from datetime import datetime, timedelta
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from boltons.queueutils import PriorityQueue


# 同名任务代表同一项工作。最后一行将“处理退货”的优先级从 1 提高到 3。
TASKS = """\
task,priority,minutes
处理退货,1,10
核对库存,2,15
补充货架,2,20
整理单据,1,5
处理退货,3,10
"""


def make_schedule(stream, start):
    """读完所有任务更新后，按优先级依次安排时间。"""
    queue = PriorityQueue()
    durations = {}
    for row in csv.DictReader(stream):
        task = row["task"]
        queue.add(task, priority=int(row["priority"]))
        durations[task] = timedelta(minutes=int(row["minutes"]))

    while queue:
        task = queue.pop()
        end = start + durations[task]
        yield start, end, task
        start = end


def main():
    start = datetime.strptime("09:00", "%H:%M")
    schedule = list(make_schedule(StringIO(TASKS), start))
    tasks = [task for _, _, task in schedule]
    assert tasks == ["处理退货", "核对库存", "补充货架", "整理单据"]
    assert schedule[-1][1] == start + timedelta(minutes=50)

    for begin, end, task in schedule:
        print(f"{begin:%H:%M}–{end:%H:%M}  {task}")


if __name__ == "__main__":
    main()
