"""用 Werkzeug 测试客户端在进程内请求一个 WSGI 应用。"""

import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))
# 未安装 MarkupSafe 时，使用工作区内相邻的依赖源码。
sys.path.append(str(root.parent / "oss-markupsafe" / "src"))

from werkzeug import Client, Request, Response


@Request.application
def application(request: Request) -> Response:
    name = request.args.get("name", "World")
    return Response(f"Hello, {name}!")


if __name__ == "__main__":
    client = Client(application)
    for path in ("/", "/?name=Werkzeug"):
        with client.get(path) as response:
            print(f"GET {path} -> {response.status}")
            print(response.text)
