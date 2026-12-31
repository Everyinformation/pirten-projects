"""用模拟订单演示仓库当天的发货队列。"""

import sys
from datetime import time
from pathlib import Path

# 优先加载本项目 src 目录中的 sortedcontainers。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from sortedcontainers import SortedDict


def enqueue(queue, order_id, deadline):
    # 相同截止时间的订单放在同一批，按接单顺序发货。
    queue.setdefault(deadline, []).append(order_id)


def take_due(queue, cutoff):
    """按截止时间取出本轮应发的订单，包含恰好在 cutoff 到期的订单。"""
    due = []
    while queue and queue.peekitem(0)[0] <= cutoff:
        _, batch = queue.popitem(0)
        due.extend(batch)
    return due


def show_queue(label, queue):
    print(label)
    for deadline, batch in queue.items():
        print(f'  {deadline:%H:%M}  {"、".join(batch)}')


def main():
    queue = SortedDict()
    enqueue(queue, 'C03', time(11, 30))
    enqueue(queue, 'B02', time(10, 0))
    enqueue(queue, 'A01', time(10, 0))
    show_queue('初始发货队列', queue)

    enqueue(queue, 'D04', time(9, 45))
    show_queue('加入加急订单 D04 后', queue)

    cutoff = time(10, 0)
    due = take_due(queue, cutoff)
    print(f'{cutoff:%H:%M} 本轮发货顺序', '、'.join(due))
    show_queue('剩余发货队列', queue)

    assert due == ['D04', 'B02', 'A01']
    assert queue == {time(11, 30): ['C03']}
    assert take_due(queue, cutoff) == []


if __name__ == '__main__':
    main()
