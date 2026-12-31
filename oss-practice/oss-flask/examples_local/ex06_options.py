"""对比 Flask 自动处理、禁用和自定义 OPTIONS 请求的效果。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from flask import Flask

app = Flask(__name__)


@app.get("/auto")
@app.get("/disabled", provide_automatic_options=False)
@app.get("/custom", provide_automatic_options=False)
def stock():
    return {"available": 5}


# 关闭自动处理后，可以为同一路径单独注册 OPTIONS 视图。
@app.route("/custom", methods=["OPTIONS"])
def stock_options():
    return "", 204, {"Allow": "GET, HEAD, OPTIONS", "X-API-Version": "1"}


if __name__ == "__main__":
    client = app.test_client()
    cases = [
        ("/auto", 200, {"GET", "HEAD", "OPTIONS"}, None),
        ("/disabled", 405, {"GET", "HEAD"}, None),
        ("/custom", 204, {"GET", "HEAD", "OPTIONS"}, "1"),
    ]
    for path, status, allowed, version in cases:
        # 三个路径的 GET 行为相同，只有 OPTIONS 处理方式不同。
        assert client.get(path).get_json() == {"available": 5}
        response = client.options(path)
        assert response.status_code == status
        assert set(response.allow) == allowed
        assert response.headers.get("X-API-Version") == version

        print("OPTIONS", path, response.status)
        print("  Allow:", ", ".join(sorted(response.allow)))
        if "X-API-Version" in response.headers:
            print("  X-API-Version:", response.headers["X-API-Version"])
