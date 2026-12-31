from faker import Faker
from faker.providers import DynamicProvider


def show_error(label: str, action) -> None:
    try:
        action()
    except Exception as exc:
        print(f"{label}: {type(exc).__name__}: {exc}")
    else:
        print(f"{label}: no error")


def main() -> None:
    fake = Faker("en_US")
    fake.seed_instance(2024)

    print(f"empty_parse: {fake.parse('')!r}")
    print(f"special_parse: {fake.parse('保留 ★ {{ name }} 😀')}")
    print(f"special_numerify: {fake.numerify('ID #$%!@')}")

    show_error("unknown_formatter", lambda: fake.parse("{{ missing_formatter }}"))
    show_error("negative_digits", lambda: fake.random_number(digits=-1))
    show_error("invalid_locale", lambda: Faker("xx_YY"))

    empty_provider = DynamicProvider(provider_name="empty_value", elements=[])
    fake.add_provider(empty_provider)
    show_error("empty_dynamic_provider", lambda: fake.empty_value())
    show_error("invalid_optional_probability", lambda: fake.optional.name(prob=0))


if __name__ == "__main__":
    main()
