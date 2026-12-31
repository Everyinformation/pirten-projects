"""演示 upsert 匹配时更新、未匹配时插入。"""

from tinydb import Query, TinyDB
from tinydb.storages import MemoryStorage


def main():
    with TinyDB(storage=MemoryStorage) as db:
        user = Query()
        db.insert({"name": "Ada", "age": 22})
        print("初始", db.all())

        updated_ids = db.upsert({"name": "Ada", "age": 23}, user.name == "Ada")
        print("更新", updated_ids, db.all())

        inserted_ids = db.upsert({"name": "Bob", "age": 30}, user.name == "Bob")
        print("插入", inserted_ids, db.all())


if __name__ == "__main__":
    main()
