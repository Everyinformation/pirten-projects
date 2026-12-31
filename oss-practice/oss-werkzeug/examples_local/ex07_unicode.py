"""演示中文路径、重复的中文查询参数和 UTF-8 响应。"""

import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))
# 未安装 MarkupSafe 时，使用工作区内相邻的依赖源码。
sys.path.append(str(root.parent / "oss-markupsafe" / "src"))

from werkzeug import Client, Request, Response
from werkzeug.routing import Map, Rule
from werkzeug.urls import iri_to_uri, uri_to_iri

routes = Map([Rule("/books/<title>", endpoint="book")])


@Request.application
def application(request: Request) -> Response:
    _, values = routes.bind_to_request(request).match()
    tags = request.args.getlist("标签")
    return Response(f"《{values['title']}》 {'、'.join(tags)}")


if __name__ == "__main__":
    iri = "/books/月球花园?标签=科幻&标签=🌙"
    uri = iri_to_uri(iri)
    assert uri.isascii()
    assert uri_to_iri(uri) == iri
    print("IRI ->", iri)
    print("URI ->", uri)

    with Client(application).get(uri) as response:
        assert response.status_code == 200
        assert response.request.path == "/books/月球花园"
        assert response.request.args.getlist("标签") == ["科幻", "🌙"]
        assert response.text == "《月球花园》 科幻、🌙"
        # Content-Length 按编码后的字节数计算。
        assert response.content_length == len(response.text.encode("utf-8"))
        print("请求路径 ->", response.request.path)
        print("标签 ->", response.request.args.getlist("标签"))
        print(f"{response.status} -> {response.text}")
        print(f"正文长度 -> {len(response.text)} 个字符，{response.content_length} 字节")
