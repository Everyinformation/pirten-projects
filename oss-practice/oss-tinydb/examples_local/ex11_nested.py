"""查询嵌套字段，并用 fragment 匹配嵌套字典中的多个键值对。"""

from tinydb import Query, TinyDB
from tinydb.storages import MemoryStorage


def main():
    with TinyDB(storage=MemoryStorage) as db:
        db.insert_multiple([
            {"name": "Ada", "profile": {"city": "北京", "role": "开发", "age": 22}},
            {"name": "Bob", "profile": {"city": "北京", "role": "设计"}},
            {"name": "Chen", "profile": {"city": "上海", "role": "开发"}},
        ])

        in_beijing = Query().profile.city == "北京"
        print("嵌套字段", [doc["name"] for doc in db.search(in_beijing)])

        developers = Query().profile.fragment({"city": "北京", "role": "开发"})
        print("fragment", [doc["name"] for doc in db.search(developers)])


if __name__ == "__main__":
    main()
