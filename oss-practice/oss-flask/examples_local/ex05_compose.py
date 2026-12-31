"""用 Flask、csv 和 io 在内存中生成并下载库存报表。"""

import csv
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from flask import Flask, send_file

app = Flask(__name__)
STOCK = [
    ("notebook", "笔记本, A5", 5),
    ("pen", "黑色签字笔", 12),
]


@app.get("/reports/stock.csv")
def download_stock():
    # csv.writer 写入文本，send_file 接收二进制文件对象。
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["sku", "name", "available"])
    writer.writerows(STOCK)

    return send_file(
        io.BytesIO(output.getvalue().encode("utf-8")),
        mimetype="text/csv",
        as_attachment=True,
        download_name="stock.csv",
    )


if __name__ == "__main__":
    client = app.test_client()
    with client.get("/reports/stock.csv") as response:
        assert response.status_code == 200
        assert response.mimetype == "text/csv"
        disposition = response.headers["Content-Disposition"]
        assert disposition == "attachment; filename=stock.csv"

        # 重新解析下载内容，确认商品名里的逗号不会导致额外分列。
        text = response.get_data(as_text=True)
        rows = list(csv.reader(io.StringIO(text, newline="")))
        assert rows[0] == ["sku", "name", "available"]
        assert rows[1:] == [[sku, name, str(count)] for sku, name, count in STOCK]

        print(response.status)
        print(response.mimetype)
        print(disposition)
        print(text, end="")
