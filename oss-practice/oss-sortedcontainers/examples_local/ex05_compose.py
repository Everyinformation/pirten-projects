"""用 deque 和 SortedList 计算最近 5 次模拟响应耗时的中位数。"""

import sys
from collections import deque
from pathlib import Path
from statistics import median

# 优先加载本项目 src 目录中的 sortedcontainers。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from sortedcontainers import SortedList


def main():
    readings_ms = [20, 22, 20, 80, 21, 23, 24, 22, 19]
    window_size = 5
    window = deque()
    ordered = SortedList()

    for step, reading in enumerate(readings_ms, start=1):
        if len(window) == window_size:
            # 按到达顺序淘汰最早的读数，重复值只删除一份。
            oldest = window.popleft()
            ordered.remove(oldest)

        window.append(reading)
        ordered.add(reading)

        if len(window) == window_size:
            # 5 个读数排好序后，第 3 个就是中位数。
            middle = ordered[window_size // 2]
            assert middle == median(window)
            print(f'第 {step} 次  最近 5 次 {list(window)}  中位数 {middle} ms')


if __name__ == '__main__':
    main()
