"""用 tinydb.operations 逐步修改和删除库存字段。"""

from tinydb import TinyDB, operations
from tinydb.storages import MemoryStorage


def main():
    with TinyDB(storage=MemoryStorage) as db:
        doc_id = db.insert({"name": "笔", "stock": 10})
        print("初始", db.get(doc_id=doc_id))

        for label, operation in [
            ("increment", operations.increment("stock")),
            ("decrement", operations.decrement("stock")),
            ("add", operations.add("stock", 5)),
            ("subtract", operations.subtract("stock", 3)),
            ("set", operations.set("stock", 20)),
            ("delete", operations.delete("stock")),
        ]:
            db.update(operation, doc_ids=[doc_id])
            print(label, db.get(doc_id=doc_id))


if __name__ == "__main__":
    main()
