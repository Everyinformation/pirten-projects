import gc
import weakref

from blinker import Signal


class Watcher:
    def __init__(self, name):
        self.name = name

    def watch(self, sender):
        return self.name


def send_and_report(signal):
    # 只保留接收者返回的名称，避免绑定方法延长实例的生命周期。
    names = sorted(name for _, name in signal.send("棋局 A"))
    print("收到信号的接收者", names)
    return names


if __name__ == "__main__":
    started = Signal()
    weak_watcher = Watcher("weak=True")
    strong_watcher = Watcher("weak=False")
    weak_ref = weakref.ref(weak_watcher)
    strong_ref = weakref.ref(strong_watcher)
    started.connect(weak_watcher.watch, weak=True)
    started.connect(strong_watcher.watch, weak=False)

    before = send_and_report(started)
    assert before == ["weak=False", "weak=True"]

    del weak_watcher, strong_watcher
    gc.collect()
    print("弱引用实例已回收", weak_ref() is None)
    print("强引用实例已回收", strong_ref() is None)
    assert weak_ref() is None
    after = send_and_report(started)
    assert after == ["weak=False"]

    remaining = strong_ref()
    assert remaining is not None
    started.disconnect(remaining.watch)
    del remaining
    gc.collect()
    print("断开后，强引用实例已回收", strong_ref() is None)
    assert strong_ref() is None
