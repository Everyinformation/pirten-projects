"""用 csv 解析 INI 中的报表列名，再用 json 输出报表配置。"""

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from iniconfig import IniConfig


def parse_columns(value: str) -> list[str]:
    """按一行 CSV 读取列名，保留引号内的逗号。"""
    return next(csv.reader([value], skipinitialspace=True))


def main() -> None:
    data = """[report]
title = 温室监测
columns = 测点, "坐标 (x,y)", 温度 (°C)
limit = 50
"""
    report = IniConfig.parse("report.ini", data=data)["report"]
    settings = {
        "title": report["title"],
        "columns": report.get("columns", default=[], convert=parse_columns),
        "limit": report.get("limit", default=100, convert=int),
    }
    print(json.dumps(settings, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
