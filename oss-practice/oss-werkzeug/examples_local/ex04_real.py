"""用表单和重定向模拟一个小型图书借还应用。"""

import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))
# 未安装 MarkupSafe 时，使用工作区内相邻的依赖源码。
sys.path.append(str(root.parent / "oss-markupsafe" / "src"))

from werkzeug import Client, Request, Response
from werkzeug.exceptions import BadRequest, Conflict, NotFound
from werkzeug.routing import Map, Rule
from werkzeug.utils import redirect

routes = Map([Rule("/books/<int:book_id>", endpoint="book", methods=["GET", "POST"])])
catalog = {7: "月球花园", 8: "云朵图鉴"}


def create_app():
    # 每个编号代表一本实体书，借出记录只保存在当前应用的内存中。
    borrowed: set[int] = set()

    @Request.application
    def application(request: Request) -> Response:
        adapter = routes.bind_to_request(request)
        endpoint, values = adapter.match()
        book_id = values["book_id"]
        if book_id not in catalog:
            raise NotFound("没有这本书")

        if request.method == "POST":
            action = request.form.get("action")
            if action == "borrow":
                if book_id in borrowed:
                    raise Conflict("这本书已借出")
                borrowed.add(book_id)
            elif action == "return":
                if book_id not in borrowed:
                    raise Conflict("这本书尚未借出")
                borrowed.remove(book_id)
            else:
                raise BadRequest("请选择借书或还书")

            # 提交后用 GET 查看新状态，刷新详情页不会重复提交表单。
            return redirect(adapter.build(endpoint, values), code=303)

        status = "已借出" if book_id in borrowed else "可借"
        return Response(f"《{catalog[book_id]}》{status}")

    return application


if __name__ == "__main__":
    client = Client(create_app())
    path = "/books/7"
    with client.get(path) as response:
        assert response.status_code == 200
        assert response.text == "《月球花园》可借"
        print(f"GET {path} -> {response.status} {response.text}")

    for action, expected_code, expected_text in [
        ("borrow", 200, "《月球花园》已借出"),
        ("borrow", 409, "这本书已借出"),
        ("return", 200, "《月球花园》可借"),
        ("return", 409, "这本书尚未借出"),
        ("unknown", 400, "请选择借书或还书"),
    ]:
        with client.post(
            path, data={"action": action}, follow_redirects=True
        ) as response:
            assert response.status_code == expected_code
            if expected_code == 200:
                (submitted,) = response.history
                assert submitted.status_code == 303
                assert submitted.location == path
                assert response.request.method == "GET"
                assert response.text == expected_text
                print(
                    f"POST {action} -> {submitted.status} -> GET {path} "
                    f"-> {response.status} {response.text}"
                )
            else:
                assert not response.history
                assert expected_text in response.text
                print(f"POST {action} -> {response.status} {expected_text}")

    with client.get("/books/99") as response:
        assert response.status_code == 404
        print(f"GET /books/99 -> {response.status}")
