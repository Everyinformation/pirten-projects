from faker import Faker
from faker.utils.text import slugify


def main() -> None:
    chinese = Faker("zh_CN")
    chinese.seed_instance(1314)

    print("zh_name:", chinese.name())
    print("zh_address:", chinese.address().replace("\n", " | "))
    print("zh_sentence:", chinese.sentence(nb_words=5, variable_nb_words=False))
    print("zh_lexify:", chinese.lexify("编码: ??", letters="甲乙丙丁"))

    japanese = Faker("ja_JP")
    japanese.seed_instance(1314)
    print("ja_name:", japanese.name())

    value = "北京 测试 / Café"
    print("unicode_slug:", slugify(value, allow_unicode=True))
    print("ascii_slug:", slugify(value))


if __name__ == "__main__":
    main()
