"""用 any、all 和自定义谓词 test 查询技能列表。"""

from tinydb import Query, TinyDB
from tinydb.storages import MemoryStorage


def has_at_least(skills, count):
    return len(skills) >= count


def main():
    with TinyDB(storage=MemoryStorage) as db:
        db.insert_multiple([
            {"name": "Ada", "skills": ["Python", "SQL", "Git"]},
            {"name": "Bob", "skills": ["Python"]},
            {"name": "Chen", "skills": ["Go", "Rust"]},
        ])

        skills = Query().skills
        targets = ["Python", "SQL"]
        for label, condition in [
            ("any", skills.any(targets)),
            ("all", skills.all(targets)),
            ("test", skills.test(has_at_least, 2)),
        ]:
            print(label, [doc["name"] for doc in db.search(condition)])


if __name__ == "__main__":
    main()
