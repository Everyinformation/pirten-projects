"""用年龄和城市演示查询条件的与、或、非。"""

from tinydb import Query, TinyDB
from tinydb.storages import MemoryStorage


def main():
    with TinyDB(storage=MemoryStorage) as db:
        db.insert_multiple([
            {"name": "Ada", "age": 22, "city": "北京"},
            {"name": "Bob", "age": 30, "city": "北京"},
            {"name": "Chen", "age": 37, "city": "上海"},
            {"name": "Dana", "age": 25, "city": "上海"},
        ])

        user = Query()
        for label, condition in [
            ("与 (&)", (user.age >= 30) & (user.city == "北京")),
            ("或 (|)", (user.age >= 30) | (user.city == "北京")),
            ("非 (~)", ~(user.city == "北京")),
        ]:
            print(label, [doc["name"] for doc in db.search(condition)])


if __name__ == "__main__":
    main()
