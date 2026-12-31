"""结合 csv、io 和 statistics 汇总一次模拟构建中各步骤的耗时。"""

import csv
import io
import statistics
import sys
from pathlib import Path

# 直接运行脚本时，优先从本项目根目录导入 humanfriendly。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from humanfriendly import format_timespan, parse_timespan


BUILD_CSV = """step,duration
准备环境,500ms
编译,24s
运行测试,1.5m
打包,5.5s
"""


def main():
    # 先把不同单位的耗时统一换算成秒，再做统计和比较。
    rows = csv.DictReader(io.StringIO(BUILD_CSV))
    steps = [(row["step"], parse_timespan(row["duration"])) for row in rows]
    durations = [seconds for _, seconds in steps]
    slowest, elapsed = max(steps, key=lambda step: step[1])

    print("构建总耗时", format_timespan(sum(durations)))
    print("每步平均耗时", format_timespan(statistics.mean(durations)))
    print("每步耗时中位数", format_timespan(statistics.median(durations)))
    print(f"最慢步骤 {slowest}（{format_timespan(elapsed)}）")


if __name__ == "__main__":
    main()
