"""演示 HTTPX 中较少直接使用的 Client 选项。"""

import httpx


def main() -> None:
    events: list[str] = []
    trace_ids: list[str] = []

    def default_handler(request: httpx.Request) -> httpx.Response:
        trace_id = request.extensions["trace_id"]
        trace_ids.append(trace_id)
        return httpx.Response(200, json={"route": "default", "trace_id": trace_id})

    def mounted_handler(request: httpx.Request) -> httpx.Response:
        trace_id = request.extensions["trace_id"]
        trace_ids.append(trace_id)
        body = "café".encode("utf-16-le")
        return httpx.Response(200, content=body)

    def on_request(request: httpx.Request) -> None:
        events.append(f"request:{request.method}:{request.url}")

    def on_response(response: httpx.Response) -> None:
        events.append(f"response:{response.status_code}:{response.url}")

    client = httpx.Client(
        transport=httpx.MockTransport(default_handler),
        mounts={
            "https://special.example.test": httpx.MockTransport(mounted_handler),
        },
        default_encoding=lambda content: "utf-16-le",
        event_hooks={"request": [on_request], "response": [on_response]},
        trust_env=False,
    )
    try:
        default_response = client.get(
            "https://normal.example.test/ping",
            extensions={"trace_id": "primary"},
        )
        mounted_response = client.get(
            "https://special.example.test/message",
            extensions={"trace_id": "mounted"},
        )
    finally:
        client.close()

    print("default route:", default_response.json())
    print("mounted text:", mounted_response.text)
    print("trace IDs:", trace_ids)
    print("events:", events)


if __name__ == "__main__":
    main()
