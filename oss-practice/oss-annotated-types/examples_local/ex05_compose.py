"""从内存中的 CSV 筛选相对湿度读数，计算有效读数的平均值。"""

import csv
import sys
from io import StringIO
from pathlib import Path
from statistics import fmean
from typing import Annotated, get_args

# 直接运行此脚本时，优先导入项目根目录下的源码。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from annotated_types import Interval, IsFinite

Humidity = Annotated[IsFinite[float], Interval(ge=0, le=100)]
CSV_DATA = """sample,humidity
A,41.5
B,NaN
C,105
D,
E,55
F,62.5
"""


def parse_humidity(text: str) -> Humidity:
    # 嵌套的 Annotated 会展开，内层 IsFinite 的谓词排在区间之前。
    _, finite, limits = get_args(Humidity)
    try:
        value = float(text)
    except ValueError as exc:
        raise ValueError("读数为空或格式错误") from exc
    if not finite.func(value):
        raise ValueError("读数必须是有限数")
    if not limits.ge <= value <= limits.le:
        raise ValueError(f"读数超出 {limits.ge}% 至 {limits.le}% 的范围")
    return value


def main() -> None:
    readings = []
    for row in csv.DictReader(StringIO(CSV_DATA)):
        try:
            readings.append(parse_humidity(row["humidity"]))
        except ValueError as exc:
            print(f"跳过样本 {row['sample']}（{row['humidity']!r}），{exc}")

    assert readings == [41.5, 55.0, 62.5]
    print(f"有效样本 {len(readings)} 个，平均相对湿度 {fmean(readings):.1f}%")


if __name__ == "__main__":
    main()
