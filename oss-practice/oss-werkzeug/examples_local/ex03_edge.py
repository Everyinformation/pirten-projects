"""观察空参数、特殊字符和 JSON 解析错误如何影响请求结果。"""

import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))
# 未安装 MarkupSafe 时，使用工作区内相邻的依赖源码。
sys.path.append(str(root.parent / "oss-markupsafe" / "src"))

from werkzeug import Client, Request, Response


@Request.application
def application(request: Request) -> Response:
    if request.method == "POST":
        request.get_json()
        return Response(status=204)

    # 用 repr 显示列表中的空字符串，便于区分空值和缺失的参数。
    return Response(repr(request.args.getlist("tag")))


if __name__ == "__main__":
    client = Client(application)
    for path, expected in [
        ("/", []),
        ("/?tag=", [""]),
        ("/?tag=C%2B%2B&tag=a+b&tag=x%26y", ["C++", "a b", "x&y"]),
        ("/?tag=%FF", ["%FF"]),
    ]:
        with client.get(path) as response:
            assert response.status_code == 200
            assert response.text == repr(expected)
            print(f"GET {path} -> {response.text}")

    for content_type, body, expected_status in [
        ("application/json", "{}", 204),
        ("application/json", "", 400),
        ("application/json", "{", 400),
        ("text/plain", "{}", 415),
    ]:
        with client.post("/", data=body, content_type=content_type) as response:
            assert response.status_code == expected_status
            print(f"POST {content_type} {body!r} -> {response.status}")
