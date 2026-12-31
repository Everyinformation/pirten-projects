"""用 Flask 模拟文具店的库存查询和商品预留。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from flask import Flask, request, url_for


def create_app():
    app = Flask(__name__)
    # 仅用于进程内演示，每次创建应用都从初始库存开始。
    stock = {"notebook": 5, "pen": 12}
    reservations = {}

    @app.get("/stock/<sku>")
    def get_stock(sku):
        if sku not in stock:
            return {"error": "unknown_sku"}, 404
        return {"sku": sku, "available": stock[sku]}

    @app.post("/stock/<sku>/reservations")
    def reserve(sku):
        if sku not in stock:
            return {"error": "unknown_sku"}, 404

        data = request.get_json()
        quantity = data.get("quantity") if isinstance(data, dict) else None
        if type(quantity) is not int or quantity <= 0:
            return {"error": "invalid_quantity"}, 400
        if quantity > stock[sku]:
            return {"error": "insufficient_stock", "available": stock[sku]}, 409

        stock[sku] -= quantity
        reservation_id = len(reservations) + 1
        record = {"id": reservation_id, "sku": sku, "quantity": quantity}
        reservations[reservation_id] = record
        location = url_for("get_reservation", reservation_id=reservation_id)
        return record, 201, {"Location": location}

    @app.get("/reservations/<int:reservation_id>")
    def get_reservation(reservation_id):
        if reservation_id not in reservations:
            return {"error": "unknown_reservation"}, 404
        return reservations[reservation_id]

    return app


if __name__ == "__main__":
    client = create_app().test_client()
    product = "/stock/notebook"

    initial = client.get(product)
    assert initial.status_code == 200
    assert initial.get_json()["available"] == 5
    print("初始库存", initial.status, initial.get_json())

    created = client.post(f"{product}/reservations", json={"quantity": 3})
    assert created.status_code == 201
    location = created.headers["Location"]
    print("预留 3 本", created.status, location)

    saved = client.get(location)
    assert saved.status_code == 200
    expected = {"id": 1, "sku": "notebook", "quantity": 3}
    assert saved.get_json() == created.get_json() == expected
    print("查询预留单", saved.status, saved.get_json())

    rejected = client.post(f"{product}/reservations", json={"quantity": 4})
    assert rejected.status_code == 409
    assert rejected.get_json() == {"error": "insufficient_stock", "available": 2}
    print("再预留 4 本", rejected.status, rejected.get_json())

    remaining = client.get(product)
    assert remaining.status_code == 200
    assert remaining.get_json()["available"] == 2
    print("剩余库存", remaining.status, remaining.get_json())
