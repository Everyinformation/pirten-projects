"""用标准库和 Toolz 从 CSV 文本计算各温室的平均温度。"""

import csv
import sys
from io import StringIO
from pathlib import Path
from statistics import mean

# 直接运行脚本时，优先加载项目根目录下的 toolz。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from toolz import compose, curried, pipe


def average_by_zone(csv_text):
    # compose 从右向左执行，依次取出温度列、转换为浮点数、求平均值。
    average = compose(mean, curried.map(float), curried.pluck("temp_c"))

    with StringIO(csv_text, newline="") as stream:
        return pipe(
            csv.DictReader(stream),
            curried.filter(lambda row: row["status"] == "ok"),
            curried.groupby("zone"),
            curried.valmap(average),
        )


def main():
    # 模拟传感器导出的 CSV，其中一条故障记录没有温度值。
    readings = """zone,temp_c,status
东棚,21.0,ok
西棚,19.5,ok
东棚,,error
东棚,22.0,ok
西棚,20.5,ok
"""
    averages = average_by_zone(readings)
    assert averages == {"东棚": 21.5, "西棚": 20.0}
    for zone, temperature in averages.items():
        print(f"{zone}平均温度 {temperature:.1f} °C")


if __name__ == "__main__":
    main()
