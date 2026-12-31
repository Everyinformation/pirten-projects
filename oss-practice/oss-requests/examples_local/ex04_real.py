"""从离线分页接口读取文具库存，生成补货清单。"""

import json
import sys
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import requests

INVENTORY_URL = "https://example.invalid/inventory"


def fetch_inventory(session):
    items = []
    url = INVENTORY_URL
    while url:
        response = session.get(url, timeout=5)
        response.raise_for_status()
        items.extend(response.json()["items"])
        # 从 Link 响应头读取下一页地址，末页没有 next 链接。
        url = response.links.get("next", {}).get("url")
    return items


def main():
    with requests.Session() as session:
        session.trust_env = False
        session.mount("https://", InventoryAdapter())
        items = fetch_inventory(session)

    print(f"文具补货清单（已检查 {len(items)} 种商品）")
    total = 0
    for item in items:
        shortage = item["target"] - item["stock"]
        if shortage > 0:
            print(
                f"{item['name']}  库存 {item['stock']}  "
                f"目标 {item['target']}  补货 {shortage} 件"
            )
            total += shortage
    print(f"合计补货 {total} 件")


class InventoryAdapter(requests.adapters.BaseAdapter):
    """用两页虚构库存模拟接口，所有响应都在内存中生成。"""

    pages = {
        INVENTORY_URL: [
            {"name": "铅笔", "stock": 8, "target": 20},
            {"name": "尺子", "stock": 5, "target": 5},
        ],
        f"{INVENTORY_URL}?page=2": [
            {"name": "橡皮", "stock": 0, "target": 6},
            {"name": "胶带", "stock": 9, "target": 4},
        ],
    }

    def send(self, request, **kwargs):
        response = requests.Response()
        response.request = request
        response.url = request.url
        response.headers["Content-Type"] = "application/json"
        if request.url in self.pages:
            response.status_code = 200
            data = {"items": self.pages[request.url]}
            if request.url == INVENTORY_URL:
                response.headers["Link"] = f'<{INVENTORY_URL}?page=2>; rel="next"'
        else:
            response.status_code = 404
            data = {"error": "未知库存页"}
        response.raw = BytesIO(json.dumps(data, ensure_ascii=False).encode("utf-8"))
        return response

    def close(self):
        pass


if __name__ == "__main__":
    main()
