"""按条件删除文档，再清空默认表。"""

from tinydb import Query, TinyDB
from tinydb.storages import MemoryStorage


def main():
    with TinyDB(storage=MemoryStorage) as db:
        db.insert_multiple([
            {"name": "笔", "stock": 0},
            {"name": "本子", "stock": 5},
            {"name": "橡皮", "stock": 0},
        ])

        removed_ids = db.remove(Query().stock == 0)
        print("remove() 删除的 ID", removed_ids)
        print("remove() 后", db.all())

        db.truncate()
        print("truncate() 后", db.all())


if __name__ == "__main__":
    main()
