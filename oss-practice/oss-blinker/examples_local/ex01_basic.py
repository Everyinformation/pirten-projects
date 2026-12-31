from blinker import Signal


def log_round(sender, *, round_number):
    return f"记录 {sender} 第 {round_number} 轮开始"


def notify_players(sender, *, round_number):
    return f"通知玩家：{sender} 第 {round_number} 轮开始"


if __name__ == "__main__":
    started = Signal()
    started.connect(log_round)
    started.connect(notify_players)

    results = started.send("棋局 A", round_number=1)
    for receiver, value in results:
        print(receiver.__name__, value)
