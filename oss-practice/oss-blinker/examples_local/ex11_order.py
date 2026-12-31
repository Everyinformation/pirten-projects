from blinker import Signal


def main():
    calls = []

    def make_receiver(name):
        def receive(sender):
            calls.append(name)

        return receive

    # 保留同一组接收者，避免弱引用失效，只改变订阅顺序。
    receivers = {name: make_receiver(name) for name in "ABCDE"}
    for order in ("ABCDE", "EDCBA"):
        started = Signal()
        for name in order:
            started.connect(receivers[name])

        print("connect 顺序", order)
        for attempt in range(1, 4):
            calls.clear()
            started.send("棋局 A")
            actual = "".join(calls)
            print(f"第 {attempt} 次调用 {actual}，与订阅顺序一致 {actual == order}")
            assert sorted(calls) == sorted(order)


if __name__ == "__main__":
    main()
