"""结合 toml、datetime 和 json，把维护计划转换为 JSON 日程。"""

import json
import sys
from datetime import timedelta
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 toml 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import toml


CONFIG = """
[maintenance]
title = "索引维护"
start = 2026-12-31T23:45:00+08:00
duration_minutes = 30
"""


def schedule_json(text):
    plan = toml.loads(text)["maintenance"]
    # TOML 中未加引号的日期时间会被解析为 datetime 对象。
    start = plan["start"]
    end = start + timedelta(minutes=plan["duration_minutes"])

    # JSON 没有日期时间类型，用 ISO 8601 字符串保留时区偏移。
    event = {
        "title": plan["title"],
        "start": start.isoformat(),
        "end": end.isoformat(),
    }
    return json.dumps(event, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    print(schedule_json(CONFIG))
