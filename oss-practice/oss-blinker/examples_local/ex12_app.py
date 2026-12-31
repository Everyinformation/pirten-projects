from blinker import Namespace

events = Namespace()
created = events.signal("created")
paid = events.signal("paid")
shipped = events.signal("shipped")


class Order:
    def __init__(self, order_id):
        self.order_id = order_id
        self.status = None
        self._change_status(created)

    def pay(self):
        if self.status != created.name:
            raise ValueError("只有新建订单可以付款")
        self._change_status(paid)

    def ship(self):
        if self.status != paid.name:
            raise ValueError("只有已付款订单可以发货")
        self._change_status(shipped)

    def _change_status(self, event):
        previous = self.status
        self.status = event.name
        event.send(self, previous=previous)


def main():
    history = []

    def log_change(sender, *, previous):
        history.append((sender.order_id, previous, sender.status))
        print(f"[订单 {sender.order_id}] {previous or '无'} -> {sender.status}")

    for event in (created, paid, shipped):
        event.connect(log_change)

    order = Order("A1001")
    order.pay()
    order.ship()

    assert order.status == "shipped"
    assert history == [
        ("A1001", None, "created"),
        ("A1001", "created", "paid"),
        ("A1001", "paid", "shipped"),
    ]


if __name__ == "__main__":
    main()
