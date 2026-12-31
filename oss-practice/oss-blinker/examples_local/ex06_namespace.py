from blinker import Namespace
from blinker import signal


def watch(sender):
    print("watch 收到", sender)


if __name__ == "__main__":
    started = signal("round-started")
    again = signal("round-started")
    print("默认命名空间内同名复用", started is again)
    assert started is again

    games = Namespace()
    local = games.signal("round-started")
    local_again = games.signal("round-started")
    print("自建命名空间内同名复用", local is local_again)
    assert local is local_again
    print("跨命名空间同名复用", started is local)
    assert started is not local

    started.connect(watch)
    results = again.send("棋局 A")
    assert results == [(watch, None)]
    local_results = local.send("棋局 A")
    print("自建命名空间中 send() 返回", local_results)
    assert local_results == []
