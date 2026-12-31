"""离线演示响应钩子、关闭自动重定向和手动跟随 303 跳转。"""

import sys
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import requests


def log_response(response, **kwargs):
    request = response.request
    print(f"响应钩子  {request.method} {request.path_url} → {response.status_code}")


def main():
    with requests.Session() as session:
        session.trust_env = False
        session.mount("https://", ReportAdapter())

        response = session.post(
            "https://example.invalid/reports",
            json={"type": "inventory"},
            hooks={"response": log_response},
            allow_redirects=False,
        )
        response.raise_for_status()

        # 303 会把本次 POST 转为 GET。此时可以先检查下一跳。
        follow_up = response.next
        if follow_up is None:
            return
        print("待发送请求", follow_up.method, follow_up.url)
        report = session.send(follow_up, allow_redirects=False)
        report.raise_for_status()
        print("库存报告共计", report.json()["items"], "种商品")


class ReportAdapter(requests.adapters.BaseAdapter):
    """在内存中模拟创建和读取库存报告的两个接口。"""

    def send(self, request, **kwargs):
        response = requests.Response()
        response.request = request
        response.url = request.url
        if request.method == "POST" and request.path_url == "/reports":
            response.status_code = 303
            response.headers["Location"] = "/reports/1"
            response.raw = BytesIO()
        elif request.method == "GET" and request.path_url == "/reports/1":
            response.status_code = 200
            response.headers["Content-Type"] = "application/json"
            response.raw = BytesIO(b'{"items": 4}')
        else:
            raise AssertionError(f"未预期的请求 {request.method} {request.url}")
        return response

    def close(self):
        pass


if __name__ == "__main__":
    main()
