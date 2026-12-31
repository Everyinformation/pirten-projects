from faker import Faker


def main() -> None:
    fake = Faker("en_US")
    fake.seed_instance(1234)

    print(f"name: {fake.name()}")
    print(f"email: {fake.email()}")
    print("address:")
    print(fake.address())


if __name__ == "__main__":
    main()
