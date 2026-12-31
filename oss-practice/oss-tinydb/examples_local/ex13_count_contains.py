"""统计默认表的文档总数、匹配数量，并判断是否有匹配项。"""

from tinydb import Query, TinyDB
from tinydb.storages import MemoryStorage


def main():
    with TinyDB(storage=MemoryStorage) as db:
        db.insert_multiple([
            {"name": "Ada", "city": "北京"},
            {"name": "Bob", "city": "北京"},
            {"name": "Chen", "city": "上海"},
        ])

        print("len(db)", len(db))
        for city in ["北京", "杭州"]:
            condition = Query().city == city
            print(city, "count()", db.count(condition))
            print(city, "contains()", db.contains(condition))


if __name__ == "__main__":
    main()
