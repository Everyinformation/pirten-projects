from blinker import Signal


def watch(sender):
    return f"watch 收到 {sender}"


if __name__ == "__main__":
    started = Signal()

    before = started.send("棋局 A")
    print("进入前", before)
    assert before == []

    with started.connected_to(watch):
        during = started.send("棋局 A")
        print("块内", [value for _, value in during])
        assert during == [(watch, "watch 收到 棋局 A")]

    after = started.send("棋局 A")
    print("退出后", after)
    assert after == []
