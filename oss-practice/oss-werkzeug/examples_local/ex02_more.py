"""用同一条路由匹配图书编号，并生成下一页的 URL。"""

import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))
# 未安装 MarkupSafe 时，使用工作区内相邻的依赖源码。
sys.path.append(str(root.parent / "oss-markupsafe" / "src"))

from werkzeug import Client, Request, Response
from werkzeug.routing import Map, Rule

routes = Map([Rule("/books/<int:id>", endpoint="book", methods=["GET"])])


@Request.application
def application(request: Request) -> Response:
    adapter = routes.bind_to_request(request)
    endpoint, values = adapter.match()
    page = request.args.get("page", 1, type=int)

    # id 填入路径，规则中未使用的 page 会成为查询参数。
    next_url = adapter.build(endpoint, {**values, "page": page + 1})
    return Response(f"book={values['id']} page={page} next={next_url}")


if __name__ == "__main__":
    client = Client(application)
    for path, page in [("/books/7", 1), ("/books/7?page=3", 3)]:
        with client.get(path) as response:
            assert response.status_code == 200
            assert response.text == f"book=7 page={page} next=/books/7?page={page + 1}"
            print(f"GET {path} -> {response.status}")
            print(response.text)

    with client.get("/books/abc") as response:
        assert response.status_code == 404
        print(f"GET /books/abc -> {response.status}")

    with client.post("/books/7") as response:
        assert response.status_code == 405
        assert set(response.allow) == {"GET", "HEAD"}
        print(f"POST /books/7 -> {response.status}")
        print("Allow:", ", ".join(sorted(response.allow)))
