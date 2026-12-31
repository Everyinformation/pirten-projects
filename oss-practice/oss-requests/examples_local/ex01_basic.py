"""用项目内的 Requests 发起一次 GET，响应由内存提供，全程离线。"""

import sys
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import requests


def main():
    with requests.Session() as session:
        session.trust_env = False  # 不读取环境代理或本机认证配置
        session.mount("https://", OfflineAdapter())

        response = session.get(
            "https://example.invalid/search", params={"q": "python requests"}
        )
        response.raise_for_status()
        print("请求方法", response.request.method)
        print("请求地址", response.url)
        print("状态码", response.status_code)
        print("内容类型", response.headers["Content-Type"])
        print("搜索结果", response.json()["results"])


class OfflineAdapter(requests.adapters.BaseAdapter):
    """直接返回固定的 JSON 响应，不建立网络连接。"""

    def send(self, request, **kwargs):
        response = requests.Response()
        response.request = request
        response.url = request.url
        response.status_code = 200
        response.headers["Content-Type"] = "application/json"
        response.raw = BytesIO(b'{"results": ["Requests"]}')
        return response

    def close(self):
        pass


if __name__ == "__main__":
    main()
