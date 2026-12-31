"""比较 Timezone 的四种参数形式及其匹配结果。"""

import sys
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, get_args

# 直接运行此脚本时，优先导入项目根目录下的源码。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from annotated_types import Timezone

PLUS_NINE = timezone(timedelta(hours=9))
JST = timezone(timedelta(hours=9), name="JST")


def matches(value: datetime, rule: Timezone) -> bool:
    """本例按时区名称匹配字符串，按对象相等性匹配 tzinfo。"""
    aware = value.utcoffset() is not None
    if rule.tz is None:
        return not aware
    if rule.tz is ...:
        return aware
    if isinstance(rule.tz, str):
        return aware and value.tzname() == rule.tz
    return aware and value.tzinfo == rule.tz


def main() -> None:
    samples = [datetime(2024, 1, 1, 12, tzinfo=tz) for tz in (None, UTC, JST, PLUS_NINE)]
    cases = [
        ("Timezone(None)", Annotated[datetime, Timezone(None)], ["无时区"]),
        ("Timezone(...)", Annotated[datetime, Timezone(...)], ["UTC", "JST", "UTC+09:00"]),
        ('Timezone("JST")', Annotated[datetime, Timezone("JST")], ["JST"]),
        ("Timezone(PLUS_NINE)", Annotated[datetime, Timezone(PLUS_NINE)], ["JST", "UTC+09:00"]),
    ]
    for label, hint, expected in cases:
        _, rule = get_args(hint)
        matched = [value.tzname() or "无时区" for value in samples if matches(value, rule)]
        print(f"{label} 匹配 {'、'.join(matched)}")
        assert matched == expected


if __name__ == "__main__":
    main()
