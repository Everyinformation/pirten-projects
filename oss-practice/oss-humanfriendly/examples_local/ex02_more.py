"""比较同一段时长在不同 format_timespan 参数下的显示效果。"""

import sys
from datetime import timedelta
from pathlib import Path

# 直接运行脚本时，优先从本项目根目录导入 humanfriendly。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from humanfriendly import coerce_seconds, format_timespan


def main():
    duration = timedelta(hours=1, minutes=2, seconds=3, milliseconds=500)
    print("总秒数", coerce_seconds(duration))
    print("默认显示", format_timespan(duration))
    print("max_units=2", format_timespan(duration, max_units=2))
    print("detailed=True, max_units=2", format_timespan(duration, detailed=True, max_units=2))


if __name__ == "__main__":
    main()
