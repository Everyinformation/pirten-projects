"""组合 Client 配置与 POST 参数的本地示例，不访问网络。"""

import json

import httpx


def handle_request(request: httpx.Request) -> httpx.Response:
    """检查客户端最终构造的请求，并返回本地响应。"""
    return httpx.Response(
        201,
        json={
            "client_header": request.headers["X-Client"],
            "request_header": request.headers["X-Request"],
            "content_type": request.headers["Content-Type"],
            "body": json.loads(request.content),
        },
    )


def main() -> None:
    transport = httpx.MockTransport(handle_request)
    timeout = httpx.Timeout(5.0, connect=1.0)

    with httpx.Client(
        transport=transport,
        base_url="https://example.test/api/",
        params={"source": "local"},
        headers={"X-Client": "local-demo"},
        timeout=timeout,
    ) as client:
        response = client.post(
            "items",
            params={"page": 2},
            headers={"X-Request": "example"},
            json={"name": "widget", "count": 2},
        )

        print("status:", response.status_code)
        print("request:", response.request.method, response.request.url)
        print("received:", response.json())


if __name__ == "__main__":
    main()
