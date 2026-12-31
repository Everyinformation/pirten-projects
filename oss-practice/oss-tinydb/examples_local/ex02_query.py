"""用字段相等条件演示 search() 和 get()。"""

from tinydb import Query, TinyDB
from tinydb.storages import MemoryStorage


def main():
    with TinyDB(storage=MemoryStorage) as db:
        db.insert_multiple([
            {"name": "Ada", "age": 22},
            {"name": "Bob", "age": 30},
            {"name": "Ada", "age": 37},
        ])

        is_ada = Query().name == "Ada"
        print("search():", db.search(is_ada))
        print("get():", db.get(is_ada))


if __name__ == "__main__":
    main()
