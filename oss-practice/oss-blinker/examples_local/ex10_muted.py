from blinker import Signal


def main():
    started = Signal()
    received = []

    def watch(sender):
        received.append(sender)
        print("watch 收到", sender)

    started.connect(watch)
    started.send("棋局 A")
    assert received == ["棋局 A"]

    with started.muted():
        assert list(started.receivers_for("棋局 B")) == [watch]
        results = started.send("棋局 B")
        print("静默期间 send() 返回", results)
        assert results == []
        assert received == ["棋局 A"]

    started.send("棋局 C")
    assert received == ["棋局 A", "棋局 C"]


if __name__ == "__main__":
    main()
