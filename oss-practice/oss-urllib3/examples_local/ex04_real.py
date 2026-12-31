"""离线读取分页库存接口，按缺货数量生成仓库补货清单。"""

import json
import sys
from io import BytesIO
from pathlib import Path
from unittest.mock import patch


def restock_plan(http, warehouse):
    plan = []
    page = 1
    while page is not None:
        response = http.request(
            "GET",
            "http://example.invalid/inventory",
            fields={"warehouse": warehouse, "page": str(page)},
            headers={"Accept": "application/json"},
        )
        if response.status != 200:
            raise RuntimeError(f"读取库存第 {page} 页失败，HTTP {response.status}")

        data = response.json()
        for item in data["items"]:
            missing = item["target"] - item["stock"]
            if missing > 0:
                plan.append((item["name"], missing))
        page = data["next_page"]

    return sorted(plan, key=lambda row: row[1], reverse=True)


def mock_page(items, next_page):
    """将虚构的库存数据封装成内存中的 HTTP 响应。"""
    body = json.dumps({"items": items, "next_page": next_page}, ensure_ascii=False)
    return BytesIO(
        b"HTTP/1.1 200 OK\r\n"
        b"Content-Type: application/json\r\n"
        b"Connection: close\r\n\r\n" + body.encode("utf-8")
    )


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from ex01_basic import load_local_urllib3

    urllib3 = load_local_urllib3()
    warehouse = "A1"
    with patch("urllib3.util.connection.create_connection") as connect:
        connect.return_value.makefile.side_effect = [
            mock_page(
                [
                    {"name": "记号笔", "stock": 6, "target": 10},
                    {"name": "便签本", "stock": 12, "target": 10},
                ],
                next_page=2,
            ),
            mock_page(
                [
                    {"name": "文件夹", "stock": 3, "target": 15},
                    {"name": "订书机", "stock": 5, "target": 5},
                ],
                next_page=None,
            ),
        ]
        with urllib3.PoolManager(timeout=urllib3.Timeout(connect=2, read=5)) as http:
            plan = restock_plan(http, warehouse)

    assert plan == [("文件夹", 12), ("记号笔", 4)]
    print(f"{warehouse} 仓库补货清单")
    for name, quantity in plan:
        print(f"{name}  {quantity} 件")
    print(f"合计 {len(plan)} 种，{sum(quantity for _, quantity in plan)} 件")


if __name__ == "__main__":
    main()
