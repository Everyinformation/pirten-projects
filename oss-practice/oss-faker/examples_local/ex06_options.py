from collections import OrderedDict

from faker import Faker


def main() -> None:
    fake = Faker("en_US")
    fake.seed_instance(8080)

    weighted_values = OrderedDict([("small", 0.9), ("large", 0.1)])
    print(
        "uniform_choices:",
        list(fake.random_elements(weighted_values, length=5, use_weighting=False)),
    )
    print("unique_sample:", list(fake.random_elements(["a", "b", "c"], length=2, unique=True)))
    print("bounded_color:", fake.color(hue=(100, 200), color_format="rgb"))
    print("selected_profile:", fake.profile(fields=["name", "job"]))

    without_bool_uniqueness = fake.unique.exclude_types([bool])
    print("excluded_bool_uniqueness:", [without_bool_uniqueness.boolean() for _ in range(3)])

    multi_locale = Faker(["en_US", "ja_JP"])
    multi_locale.seed_instance(1)
    multi_locale.seed_locale("ja_JP", 2)
    print("seeded_locale_name:", multi_locale["ja_JP"].name())


if __name__ == "__main__":
    main()
