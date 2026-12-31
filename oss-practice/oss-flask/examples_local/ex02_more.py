"""用 POST 路由组合整数路径参数和 JSON 请求体。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入本项目的 Flask。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from flask import Flask, jsonify, request

app = Flask(__name__)


@app.route("/multiply/<int:factor>", methods=["POST"])
def multiply(factor: int):
    data = request.get_json()
    return jsonify(result=factor * data["number"])


if __name__ == "__main__":
    client = app.test_client()
    path = "/multiply/3"

    response = client.post(path, json={"number": 7})
    assert response.status_code == 200
    assert response.is_json
    assert response.get_json() == {"result": 21}
    print("POST", response.status)
    print(response.get_data(as_text=True).strip())

    # 同一路径没有注册 GET 方法。
    response = client.get(path)
    assert response.status_code == 405
    print("GET", response.status)
