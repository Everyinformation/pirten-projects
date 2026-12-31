"""HTTPX 对中文 URL 和 UTF-8 JSON 的处理示例。"""

import json

import httpx


def handle_request(request: httpx.Request) -> httpx.Response:
    payload = json.loads(request.content)
    return httpx.Response(
        200,
        json={
            "message": "已收到",
            "host": request.url.host,
            "echo": payload,
        },
    )


def main() -> None:
    url = httpx.URL(
        "https://例子.测试/欢迎",
        params={"q": "中文 空格"},
    )

    with httpx.Client(transport=httpx.MockTransport(handle_request)) as client:
        response = client.post(
            url,
            json={"title": "学习 HTTPX", "text": "你好，世界"},
        )

    data = response.json()
    print("url:", response.url)
    print("host:", response.url.host)
    print("raw host:", response.url.raw_host)
    print("message:", data["message"])
    print("echo:", data["echo"])


if __name__ == "__main__":
    main()
