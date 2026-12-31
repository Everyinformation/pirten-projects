"""HTTPX 的空输入、特殊字符和异常输入边界示例。"""

import httpx


def main() -> None:
    empty_params = httpx.QueryParams("")
    print("empty params:", repr(str(empty_params)), empty_params.get_list("missing"))

    special_url = httpx.URL(
        "https://example.test/search",
        params={"q": "a b", "tag": "中国"},
    )
    print("special URL:", special_url)

    empty_response = httpx.Response(204, content=b"")
    print(
        "empty response:",
        empty_response.status_code,
        repr(empty_response.content),
        repr(empty_response.text),
    )

    try:
        httpx.URL("https://example.test:bad")
    except httpx.InvalidURL as exc:
        print("invalid URL:", type(exc).__name__, str(exc))

    try:
        httpx.Timeout()
    except ValueError as exc:
        print("empty timeout:", type(exc).__name__, str(exc))


if __name__ == "__main__":
    main()
