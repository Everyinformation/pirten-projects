from blinker import Signal


def watch(sender):
    print("watch 收到", sender)


def never_connected(sender):
    print("never_connected 收到", sender)


if __name__ == "__main__":
    started = Signal()
    started.connect(watch)

    result = started.disconnect(never_connected)
    print("disconnect(never_connected) 返回", result)
    assert result is None
    before = started.send("棋局 A")
    assert before == [(watch, None)]

    result = started.disconnect(watch)
    print("disconnect(watch) 返回", result)
    assert result is None
    after = started.send("棋局 A")
    print("断开 watch 后，send() 返回", after)
    assert after == []
