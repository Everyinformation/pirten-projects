"""比较查询参数缺失、空值、特殊字符和同名多值的处理结果。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入本项目的 Flask。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from flask import Flask, request

app = Flask(__name__)


@app.get("/echo")
def echo():
    # 下标取第一个值，缺少 q 时触发 400。getlist 保留所有同名值。
    return {"first": request.args["q"], "values": request.args.getlist("q")}


if __name__ == "__main__":
    client = app.test_client()

    response = client.get("/echo")
    assert response.status_code == 400
    print("缺少 q", response.status)

    cases = [
        ("空值", [""]),
        ("特殊字符", ["茶 + 咖啡 & 50%"]),
        ("同名多值", ["red", "blue"]),
    ]
    for label, values in cases:
        response = client.get("/echo", query_string={"q": values})
        assert response.status_code == 200
        data = response.get_json()
        assert data == {"first": values[0], "values": values}
        print(label, response.status, data)
