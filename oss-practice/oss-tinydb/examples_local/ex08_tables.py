"""创建和查看命名表，再删除其中一张表。"""

from tinydb import TinyDB
from tinydb.storages import MemoryStorage


def main():
    with TinyDB(storage=MemoryStorage) as db:
        users = db.table("users")
        products = db.table("products")
        users.insert({"name": "Ada"})
        products.insert({"name": "笔", "stock": 5})

        print("删除前的表", sorted(db.tables()))
        print("users", users.all())
        print("products", products.all())

        db.drop_table("products")
        print("删除后的表", sorted(db.tables()))
        print("users", users.all())


if __name__ == "__main__":
    main()
