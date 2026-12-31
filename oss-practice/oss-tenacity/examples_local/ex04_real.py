"""从本地订单队列取一单，合并重复商品并打印拣货清单。"""

import sys
from collections import Counter
from pathlib import Path
from queue import Empty, Queue

# 直接运行脚本时，优先导入项目根目录下的 tenacity。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tenacity import Retrying, retry_if_exception_type, stop_after_attempt, wait_fixed


def process_order(orders, before_sleep=None):
    fetch = Retrying(
        retry=retry_if_exception_type(Empty),
        stop=stop_after_attempt(3),
        wait=wait_fixed(0.1),
        before_sleep=before_sleep,
        reraise=True,
    )
    try:
        items = fetch(orders.get_nowait)
    except Empty:
        print("队列仍为空，本轮结束")
        return

    # 只重试取单，避免重复打印拣货清单。
    print(f"第 {fetch.statistics['attempt_number']} 次取单成功，拣货清单如下")
    for item, quantity in Counter(items).items():
        print(f"  {item} × {quantity}")
    print(f"合计 {len(items)} 件")
    orders.task_done()


def main():
    orders = Queue()

    def simulate_arrival(state):
        # 模拟首次取单失败后有新订单入队，无需后台线程。
        delay = state.next_action.sleep
        print(f"第 {state.attempt_number} 次取单时队列为空，{delay} 秒后重试")
        orders.put(["笔记本", "铅笔", "笔记本", "橡皮", "铅笔"])

    process_order(orders, before_sleep=simulate_arrival)


if __name__ == "__main__":
    main()
