from blinker import ANY
from blinker import Signal


class Game:
    def __init__(self, name):
        self.name = name


def watch_a(sender):
    print("watch_a 收到", sender.name)


def watch_all(sender):
    print("watch_all 收到", sender.name)


if __name__ == "__main__":
    game_a = Game("棋局 A")
    game_b = Game("棋局 B")
    started = Signal()
    started.connect(watch_a, sender=game_a)
    started.connect(watch_all, sender=ANY)

    results_a = started.send(game_a)
    results_b = started.send(game_b)
    assert {receiver for receiver, _ in results_a} == {watch_a, watch_all}
    assert results_b == [(watch_all, None)]
