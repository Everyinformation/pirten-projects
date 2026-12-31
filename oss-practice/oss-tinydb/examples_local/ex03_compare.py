"""用年龄演示比较查询和字段存在性检查。"""

from tinydb import Query, TinyDB
from tinydb.storages import MemoryStorage


def main():
    with TinyDB(storage=MemoryStorage) as db:
        db.insert_multiple([
            {"name": "Ada", "age": 22},
            {"name": "Bob", "age": 30},
            {"name": "Chen", "age": 37},
            {"name": "Dana"},
        ])

        age = Query().age
        for label, condition in [
            ("age > 30", age > 30),
            ("age < 30", age < 30),
            ("age >= 30", age >= 30),
            ("age != 30", age != 30),
            ("age.exists()", age.exists()),
        ]:
            print(label, [doc["name"] for doc in db.search(condition)])


if __name__ == "__main__":
    main()
