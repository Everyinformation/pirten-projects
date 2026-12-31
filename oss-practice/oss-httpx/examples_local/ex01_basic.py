"""最基本的 HTTPX 客户端用法，使用本地 MockTransport，不访问网络。"""

import httpx


def handle_request(request: httpx.Request) -> httpx.Response:
    """返回一个固定的本地响应，模拟远端服务。"""
    return httpx.Response(
        200,
        json={"message": "hello", "method": request.method},
    )


def main() -> None:
    transport = httpx.MockTransport(handle_request)
    with httpx.Client(transport=transport) as client:
        response = client.get("https://example.test/greeting")
        print("status:", response.status_code)
        print("url:", response.url)
        print("json:", response.json())


if __name__ == "__main__":
    main()
