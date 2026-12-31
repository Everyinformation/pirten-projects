"""用 Flask 测试客户端在进程内请求首页。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入本项目的 Flask。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from flask import Flask

app = Flask(__name__)


@app.route("/")
def hello():
    return "Hello, World!"


if __name__ == "__main__":
    client = app.test_client()
    response = client.get("/")
    print(response.status)
    print(response.get_data(as_text=True))
