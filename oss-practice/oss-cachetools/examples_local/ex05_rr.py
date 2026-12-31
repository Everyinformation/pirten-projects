"""用固定随机种子观察 RRCache 的淘汰分布。"""

import random
from collections import Counter

from cachetools import RRCache

SEED = 42
TRIALS = 3000


def evict_once():
    cache = RRCache(maxsize=3)
    cache["a"] = 1
    cache["b"] = 2
    cache["c"] = 3
    before = list(cache)
    cache["d"] = 4

    removed = [key for key in before if key not in cache]
    assert len(removed) == 1 and "d" in cache and len(cache) == 3
    return removed[0]


def main():
    # 整组实验只设置一次种子，让每轮淘汰使用随机序列中的下一个选择。
    random.seed(SEED)
    evicted = [evict_once() for _ in range(TRIALS)]
    counts = Counter(evicted)
    assert set(counts) == {"a", "b", "c"}
    assert counts.total() == TRIALS

    print(f"随机种子 {SEED}，共 {TRIALS} 轮")
    print("前 10 轮淘汰的键", " ".join(evicted[:10]))
    for key in ("a", "b", "c"):
        print(f"{key} 被淘汰 {counts[key]} 次，占 {counts[key] / TRIALS:.2%}")


if __name__ == "__main__":
    main()
