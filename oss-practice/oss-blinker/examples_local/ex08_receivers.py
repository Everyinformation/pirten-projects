import gc
import weakref

from blinker import ANY
from blinker import Signal


class Game:
    pass


def watch_all(sender):
    return "watch_all"


def watch_a(sender):
    return "watch_a"


if __name__ == "__main__":
    started = Signal()
    game_a = Game()
    started.connect(watch_all, sender=ANY, weak=False)
    started.connect(watch_a, sender=game_a)

    # 普通函数和 Game 实例的内部标识均为 id(obj)，ANY 的标识为 0。
    all_id, a_id, game_id = id(watch_all), id(watch_a), id(game_a)
    print("game_a ID", game_id)
    print("receivers", started.receivers)
    print("_by_sender", dict(started._by_sender))
    print("_by_receiver", dict(started._by_receiver))
    print("_weak_senders", started._weak_senders)

    assert started.receivers[all_id] is watch_all
    assert isinstance(started.receivers[a_id], weakref.ref)
    assert started.receivers[a_id]() is watch_a
    assert started._by_sender == {0: {all_id}, game_id: {a_id}}
    assert started._by_receiver == {all_id: {0}, a_id: {game_id}}
    assert started._weak_senders[game_id]() is game_a
    assert set(started.receivers_for(game_a)) == {watch_all, watch_a}
    assert list(started.receivers_for(Game())) == [watch_all]

    del watch_a
    gc.collect()
    print("回收 watch_a 后的 receivers", started.receivers)
    print("回收 watch_a 后的 _by_sender", dict(started._by_sender))
    assert a_id not in started.receivers
    assert a_id not in started._by_receiver
    assert a_id not in started._by_sender[game_id]
    assert list(started.receivers_for(game_a)) == [watch_all]
