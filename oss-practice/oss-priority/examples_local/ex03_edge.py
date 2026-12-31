"""演示空树调度、权重边界和非法权重。"""

import sys
from pathlib import Path

# 直接使用本项目的源码，无需安装 priority。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from priority import BadWeightError, DeadlockError, PriorityTree


def main():
    tree = PriorityTree()
    try:
        next(tree)
    except DeadlockError as error:
        print(f"空树调度 → {type(error).__name__}（{error}）")

    # 每次使用新树，避免重复的流 ID 干扰权重检查。
    for weight in (0, 1, 256, 257, 1.5):
        tree = PriorityTree()
        try:
            tree.insert_stream(stream_id=1, weight=weight)
        except BadWeightError as error:
            print(f"weight={weight} → {type(error).__name__}（{error}）")
        else:
            print(f"weight={weight} → 选中流 {next(tree)}")


if __name__ == "__main__":
    main()
