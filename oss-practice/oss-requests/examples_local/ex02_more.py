"""离线准备 POST 请求，查看查询参数、请求头和 JSON 正文。"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import requests


def main():
    payload = {"title": "Learn Requests", "done": False}
    request = requests.Request(
        "POST",
        "https://example.invalid/tasks",
        params={"field": ["id", "title"]},
        headers={"Accept": "application/json"},
        json=payload,
    )

    # prepare() 生成 PreparedRequest，停在发送之前。
    prepared = request.prepare()
    assert prepared.method == "POST"
    assert prepared.path_url == "/tasks?field=id&field=title"
    assert prepared.headers["Accept"] == "application/json"
    assert prepared.headers["Content-Type"] == "application/json"
    assert json.loads(prepared.body) == payload

    print("请求方法", prepared.method)
    print("请求地址", prepared.url)
    print("Accept", prepared.headers["Accept"])
    print("Content-Type", prepared.headers["Content-Type"])
    print("请求正文", prepared.body.decode("utf-8"))


if __name__ == "__main__":
    main()
