"""用 json、frozendict 和 Counter 按打印设置统计任务数。"""

import json
import sys
from collections import Counter
from pathlib import Path

# 优先使用本项目的源码。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from frozendict import FrozendictJsonEncoder, frozendict


JOBS = """
[
    {"paper": "A4", "mode": "黑白"},
    {"mode": "彩色", "paper": "A4"},
    {"mode": "黑白", "paper": "A4"}
]
"""


def main():
    # 解析时直接把每个 JSON 对象转换为可用作计数键的 frozendict。
    jobs = json.loads(JOBS, object_hook=frozendict)
    counts = Counter(jobs)
    assert counts == {
        frozendict(paper="A4", mode="黑白"): 2,
        frozendict(paper="A4", mode="彩色"): 1,
    }

    # 将次数添加到新记录，每行输出一个 JSON 对象。
    for settings, count in counts.most_common():
        row = settings.set("count", count)
        line = json.dumps(
            row, cls=FrozendictJsonEncoder, ensure_ascii=False, sort_keys=True
        )
        print(line)


if __name__ == "__main__":
    main()
