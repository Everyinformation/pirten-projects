"""按查询条件和文档 ID 更新字段。"""

from tinydb import Query, TinyDB
from tinydb.storages import MemoryStorage


def main():
    with TinyDB(storage=MemoryStorage) as db:
        ada_id = db.insert({"name": "Ada", "age": 22, "city": "北京"})
        db.insert({"name": "Bob", "age": 30, "city": "北京"})
        db.insert({"name": "Chen", "age": 37, "city": "上海"})

        updated = db.update({"city": "杭州"}, Query().city == "北京")
        print("按条件更新的 ID", updated)

        updated = db.update({"age": 23}, doc_ids=[ada_id])
        print("按 doc_ids 更新的 ID", updated)

        for doc in db.all():
            print(doc.doc_id, doc)


if __name__ == "__main__":
    main()
