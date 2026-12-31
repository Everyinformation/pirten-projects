import json

from faker import Faker


def make_test_users(count: int = 3) -> list[dict[str, str]]:
    fake = Faker("en_US")
    fake.seed_instance(4242)

    users = []
    for _ in range(count):
        users.append(
            {
                "id": fake.unique.uuid4(),
                "name": fake.name(),
                "email": fake.safe_email(),
                "job": fake.job(),
                "address": fake.address().replace("\n", ", "),
            }
        )
    return users


def main() -> None:
    users = make_test_users()
    assert len({user["id"] for user in users}) == len(users)
    print(json.dumps(users, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
