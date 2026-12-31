"""用 islice 和 Counter 统计各流获得的调度次数和占比。"""

import sys
from collections import Counter
from itertools import islice
from pathlib import Path

# 直接使用本项目的源码，无需安装 priority。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from priority import PriorityTree


def main():
    tree = PriorityTree()
    weights = {1: 64, 3: 32, 5: 16}
    for stream_id, weight in weights.items():
        tree.insert_stream(stream_id, weight=weight)

    # 限制迭代次数，直接统计流 ID，无需保存完整的调度序列。
    rounds = 70
    counts = Counter(islice(tree, rounds))
    print(f"前 {rounds} 次调度")
    for stream_id, weight in weights.items():
        count = counts[stream_id]
        print(f"流 {stream_id}（权重 {weight}）获选 {count} 次，占 {count / rounds:.1%}")


if __name__ == "__main__":
    main()
