from blinker import Signal


class DemoSignal(Signal):
    # 默认调用顺序不固定。此处按函数名排序，确保 check 在第二个执行。
    def receivers_for(self, sender):
        receivers = super().receivers_for(sender)
        yield from sorted(receivers, key=lambda receiver: receiver.__name__)


def main():
    calls = []

    def audit(sender, *, round_number):
        calls.append("audit")
        return f"{sender} 第 {round_number} 轮"

    def check(sender, *, round_number):
        calls.append("check")
        if round_number < 1:
            raise ValueError("轮次必须为正数")
        return round_number

    def notify(sender, *, round_number):
        calls.append("notify")

    started = DemoSignal()
    started.connect(audit)
    started.connect(check)
    started.connect(notify)

    results = started.send("棋局 A", round_number=1)
    print("正常返回", [(receiver.__name__, value) for receiver, value in results])
    assert results == [(audit, "棋局 A 第 1 轮"), (check, 1), (notify, None)]

    calls.clear()
    try:
        started.send("棋局 A", round_number=0)
    except ValueError as exc:
        print("捕获异常", type(exc).__name__, exc)
    else:
        raise AssertionError("预期 send() 抛出 ValueError")
    print("异常时实际调用", calls)
    assert calls == ["audit", "check"]


if __name__ == "__main__":
    main()
