from faker import Faker


def main() -> None:
    fake = Faker({"en_US": 2, "ja_JP": 1}, use_weighting=False)
    fake.seed_instance(2024)

    print(f"locales: {fake.locales}")
    print(f"weights: {fake.weights}")
    print(f"selected_name: {fake.name()}")
    print(f"japanese_name: {fake['ja_JP'].name()}")
    print(f"unique_first_names: {[fake.unique.first_name() for _ in range(3)]}")

    fake.unique.clear()
    print(f"after_clear: {fake.unique.first_name()}")


if __name__ == "__main__":
    main()
