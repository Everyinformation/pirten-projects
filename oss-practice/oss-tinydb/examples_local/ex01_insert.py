"""用内存数据库演示单条和批量插入。"""

from tinydb import TinyDB
from tinydb.storages import MemoryStorage


def main():
    with TinyDB(storage=MemoryStorage) as db:
        doc_id = db.insert({"name": "Ada"})
        print("insert() doc_id:", doc_id)

        doc_ids = db.insert_multiple([{"name": "Bob"}, {"name": "Chen"}])
        print("insert_multiple() doc_ids:", doc_ids)

        print("all():", db.all())


if __name__ == "__main__":
    main()
