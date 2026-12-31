"""用 csv 和 io 在内存中生成图书清单，再用 Werkzeug 提供下载。"""

import csv
import sys
from io import BytesIO, StringIO
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))
# 未安装 MarkupSafe 时，使用工作区内相邻的依赖源码。
sys.path.append(str(root.parent / "oss-markupsafe" / "src"))

from werkzeug import Client, Request, Response
from werkzeug.exceptions import NotFound
from werkzeug.http import parse_options_header
from werkzeug.utils import send_file

ROWS = [
    ["编号", "书名", "状态"],
    ["7", "月球花园", "可借"],
    ["8", '云朵图鉴, "春季版"', "已借出"],
]


@Request.application
def application(request: Request) -> Response:
    if request.path != "/books.csv":
        raise NotFound()

    # csv.writer 写入文本，send_file 接收二进制文件对象。
    with StringIO(newline="") as text:
        csv.writer(text, lineterminator="\n").writerows(ROWS)
        data = text.getvalue().encode("utf-8")

    return send_file(
        BytesIO(data),
        request.environ,
        mimetype="text/csv",
        as_attachment=True,
        download_name="books.csv",
    )


if __name__ == "__main__":
    client = Client(application)
    with client.get("/books.csv") as response:
        assert response.status_code == 200
        assert response.mimetype == "text/csv"
        disposition = response.headers["Content-Disposition"]
        kind, options = parse_options_header(disposition)
        assert kind == "attachment"
        assert options["filename"] == "books.csv"
        assert response.content_length == len(response.get_data())

        # 重新解析下载内容，验证中文、逗号和双引号都能还原。
        with StringIO(response.text, newline="") as downloaded:
            assert list(csv.reader(downloaded)) == ROWS

        print(f"GET /books.csv -> {response.status}")
        print(f"Content-Type: {response.content_type}")
        print(f"Content-Disposition: {disposition}")
        print(f"Content-Length: {response.content_length}")
        print()
        print(response.text, end="")
