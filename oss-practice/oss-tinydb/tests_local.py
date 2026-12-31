"""运行 python3 -B tests_local.py 验证 TinyDB 的基本操作。"""

import unittest

from tinydb import Query, TinyDB
from tinydb.storages import MemoryStorage


class TestTinyDB(unittest.TestCase):
    def test_insert_search_update_remove(self):
        with TinyDB(storage=MemoryStorage) as db:
            ada_id = db.insert({"name": "Ada", "age": 22})
            bob_id = db.insert({"name": "Bob", "age": 30})
            self.assertNotEqual(ada_id, bob_id)
            self.assertEqual(len(db), 2)

            is_ada = Query().name == "Ada"
            self.assertEqual(db.search(is_ada), [{"name": "Ada", "age": 22}])

            updated = db.update({"age": 23}, is_ada)
            self.assertEqual(updated, [ada_id])
            self.assertEqual(db.search(is_ada), [{"name": "Ada", "age": 23}])

            removed = db.remove(is_ada)
            self.assertEqual(removed, [ada_id])
            self.assertEqual(db.search(is_ada), [])
            self.assertEqual(db.all(), [{"name": "Bob", "age": 30}])

    def test_search_empty_database(self):
        with TinyDB(storage=MemoryStorage) as db:
            self.assertEqual(db.search(Query().name == "Ada"), [])

    def test_get_missing_document(self):
        with TinyDB(storage=MemoryStorage) as db:
            doc_id = db.insert({"name": "Ada"})
            self.assertIsNone(db.get(Query().name == "Bob"))
            self.assertIsNone(db.get(doc_id=doc_id + 1))

    def test_repeated_upsert(self):
        with TinyDB(storage=MemoryStorage) as db:
            is_ada = Query().name == "Ada"
            inserted = db.upsert({"name": "Ada", "age": 22}, is_ada)
            self.assertEqual(len(inserted), 1)

            updated = db.upsert({"name": "Ada", "age": 23}, is_ada)
            self.assertEqual(updated, inserted)
            self.assertEqual(db.all(), [{"name": "Ada", "age": 23}])

    def test_search_missing_field(self):
        with TinyDB(storage=MemoryStorage) as db:
            db.insert({"name": "Ada"})
            self.assertEqual(db.search(Query().age == 22), [])
            self.assertEqual(db.search(Query().age.exists()), [])


if __name__ == "__main__":
    unittest.main()
