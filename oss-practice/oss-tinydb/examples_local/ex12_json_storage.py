"""在临时目录中写入 JSON 文件，打印原文并重新打开数据库读回文档。"""

from pathlib import Path
from tempfile import TemporaryDirectory

from tinydb import TinyDB
from tinydb.storages import JSONStorage


def main():
    with TemporaryDirectory() as directory:
        path = Path(directory) / "db.json"
        document = {"name": "Ada", "city": "北京"}
        with TinyDB(
            path, storage=JSONStorage, encoding="utf-8", ensure_ascii=False
        ) as db:
            doc_id = db.insert(document)

        print("JSON 文件内容", path.read_text(encoding="utf-8"))

        with TinyDB(
            path, storage=JSONStorage, encoding="utf-8", access_mode="r"
        ) as db:
            result = db.get(doc_id=doc_id)
            assert result == document
            print("重新打开后读回", result)


if __name__ == "__main__":
    main()
