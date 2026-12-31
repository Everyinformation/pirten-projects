"""用 csv、io 和 wsproto 在内存中传输一份库存表。"""

import csv
import io
import sys
from pathlib import Path

# 优先加载本仓库的 wsproto，缺少 h11 时使用相邻的本地源码。
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))
if (root.parent / "oss-h11" / "h11").is_dir():
    sys.path.append(str(root.parent / "oss-h11"))

from wsproto import Connection, ConnectionType
from wsproto.events import TextMessage


def main() -> None:
    rows = [
        {"sku": "PEN-01", "quantity": "12", "note": "蓝色, 0.5 mm"},
        {"sku": "BOOK-02", "quantity": "8", "note": "方格本\n第二层"},
    ]

    # 由 csv 处理字段中的逗号和换行，StringIO 保存生成的文本。
    with io.StringIO(newline="") as buffer:
        writer = csv.DictWriter(buffer, fieldnames=["sku", "quantity", "note"])
        writer.writeheader()
        writer.writerows(rows)
        report = buffer.getvalue()

    # 模拟已完成握手的两端，一次交付整条消息。
    server = Connection(ConnectionType.SERVER)
    client = Connection(ConnectionType.CLIENT)
    client.receive_data(server.send(TextMessage(data=report)))
    (message,) = client.events()
    assert isinstance(message, TextMessage) and message.message_finished

    with io.StringIO(message.data, newline="") as buffer:
        received = list(csv.DictReader(buffer))
    assert received == rows

    for row in received:
        print(row["sku"], "库存", row["quantity"], "备注", repr(row["note"]))
    total = sum(int(row["quantity"]) for row in received)
    print(f"共 {len(received)} 种商品，库存合计 {total} 件")


if __name__ == "__main__":
    main()
