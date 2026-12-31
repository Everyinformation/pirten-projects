"""用 outcome、json 和 Counter 逐行统计模拟日志中的事件。"""

import json
import sys
from collections import Counter
from pathlib import Path


LOG_LINES = [
    '{"event": "start"}',
    '{"event": }',
    '{"event": "retry"}',
    '{"status": "ok"}',
    '{"event": "retry"}',
    '{"event": "finish"}',
]


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from outcome import Error, capture

    counts = Counter()
    for number, line in enumerate(LOG_LINES, start=1):
        result = capture(json.loads, line)
        if isinstance(result, Error) and isinstance(
            result.error, json.JSONDecodeError
        ):
            column = result.error.colno
            print(f"跳过第 {number} 行：JSON 语法错误（第 {column} 列）")
            continue

        # 只跳过预期的解析错误，其他异常由 unwrap() 重新抛出。
        record = result.unwrap()
        event = record.get("event") if isinstance(record, dict) else None
        if not isinstance(event, str) or not event.strip():
            print(f"跳过第 {number} 行：缺少有效的 event 字段")
            continue
        counts[event.strip()] += 1

    print(f"有效事件共 {sum(counts.values())} 条")
    for event, count in counts.most_common():
        print(f"  {event}: {count}")


if __name__ == "__main__":
    main()
