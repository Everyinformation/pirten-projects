import gc
import weakref

from blinker import Signal


class Watcher:
    def watch(self, sender):
        print("watch 收到", sender)


if __name__ == "__main__":
    started = Signal()
    watcher = Watcher()
    watcher_ref = weakref.ref(watcher)
    started.connect(watcher.watch, weak=True)

    # 只保留数量，避免 send() 的返回列表通过绑定方法持有实例。
    count = len(started.send("棋局 A"))
    assert count == 1

    del watcher
    gc.collect()
    print("实例已回收", watcher_ref() is None)
    assert watcher_ref() is None
    assert not started.has_receivers_for("棋局 A")

    after = started.send("棋局 A")
    print("回收后，send() 返回", after)
    assert after == []
