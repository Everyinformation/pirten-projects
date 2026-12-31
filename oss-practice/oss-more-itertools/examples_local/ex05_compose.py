"""读取模拟 CSV 记录，按机房计算平均温度。"""

import csv
import sys
from io import StringIO
from operator import itemgetter
from pathlib import Path
from statistics import fmean

READINGS = """time,room,temp_c
09:00,A,28.5
09:00,B,25.0
09:01,A,31.0
09:01,B,25.5
09:02,A,29.0
09:02,B,26.0
"""


def main():
    # 优先导入本项目根目录下的 more_itertools。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from more_itertools import map_reduce

    rows = csv.DictReader(StringIO(READINGS))
    averages = map_reduce(
        rows,
        keyfunc=itemgetter('room'),
        valuefunc=lambda row: float(row['temp_c']),
        reducefunc=fmean,
    )
    for room, average in sorted(averages.items()):
        print(f'机房 {room} 平均温度 {average:.1f} °C')


if __name__ == '__main__':
    main()
