import ast
import csv
import io
import re
import unittest
from contextlib import redirect_stdout
from datetime import date, datetime
from decimal import Decimal

from examples_local import ex06_options
from examples_local.ex05_compose import build_event_csv
from faker import Factory, Faker, Generator
from faker.providers import DynamicProvider
from faker.utils.text import slugify


class FakerCoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.fake = Faker("en_US")
        self.fake.seed_instance(1234)

    def test_basic_generation(self) -> None:
        self.assertIsInstance(self.fake.name(), str)
        self.assertTrue(self.fake.name())
        self.assertIsInstance(self.fake.address(), str)
        self.assertIsInstance(self.fake.email(), str)

    def test_seed_instance_is_reproducible(self) -> None:
        first = Faker("en_US")
        first.seed_instance(99)
        expected = (first.name(), first.random_int(min=1, max=10))

        second = Faker("en_US")
        second.seed_instance(99)
        self.assertEqual(expected, (second.name(), second.random_int(min=1, max=10)))

    def test_generator_format_and_parse(self) -> None:
        self.fake.set_arguments("small", "max_value", 10)
        formatted = self.fake.format("pyint", max_value=10)
        parsed = self.fake.parse("value={{ pyint:small }}")

        self.assertIsInstance(formatted, int)
        self.assertRegex(parsed, r"^value=\d+$")

    def test_unique_and_optional_proxies(self) -> None:
        values = [self.fake.unique.uuid4() for _ in range(3)]
        self.assertEqual(len(values), len(set(values)))
        self.assertIsInstance(self.fake.optional.boolean(prob=1), bool)
        with self.assertRaises(ValueError):
            self.fake.optional.name(prob=0)

    def test_dynamic_provider(self) -> None:
        provider = DynamicProvider("test_color", ["red"])
        self.fake.add_provider(provider)
        self.assertEqual(self.fake.test_color(), "red")

    def test_multiple_locales_and_locale_index(self) -> None:
        fake = Faker(["en_US", "ja_JP"])
        fake.seed_instance(7)
        self.assertEqual(fake.locales, ["en_US", "ja_JP"])
        self.assertIsInstance(fake["ja_JP"].name(), str)

    def test_factory_create(self) -> None:
        generator = Factory.create("en_US")
        self.assertIsInstance(generator, Generator)
        self.assertTrue(re.match(r".+", generator.name()))

    def test_empty_and_none_inputs(self) -> None:
        self.assertEqual(self.fake.parse(""), "")
        self.assertEqual(self.fake.numerify(""), "")
        self.assertEqual(self.fake.words(nb=0), [])
        self.assertEqual(self.fake.sentence(nb_words=0), "")
        self.assertEqual(self.fake.paragraph(nb_sentences=0), "")
        self.assertEqual(Faker(None).locales, ["en_US"])

    def test_extreme_numeric_inputs(self) -> None:
        self.assertEqual(self.fake.random_number(digits=0), 0)
        self.assertEqual(self.fake.random_int(min=7, max=7), 7)
        with self.assertRaises(ValueError):
            self.fake.random_number(digits=0, fix_len=True)
        with self.assertRaises(ValueError):
            self.fake.random_int(min=8, max=7)
        with self.assertRaises(ValueError):
            self.fake.text(max_nb_chars=4)

    def test_invalid_constructor_inputs(self) -> None:
        with self.assertRaises(AttributeError):
            Faker("xx_YY")
        with self.assertRaises(TypeError):
            Faker([None])

    def test_empty_dynamic_provider(self) -> None:
        self.fake.add_provider(DynamicProvider("empty_value", []))
        with self.assertRaises(ValueError):
            self.fake.empty_value()

    def test_optional_probability_boundaries(self) -> None:
        self.assertIsInstance(self.fake.optional.name(prob=1), str)
        for probability in (0, -0.1, 1.1):
            with self.subTest(probability=probability), self.assertRaises(ValueError):
                self.fake.optional.name(prob=probability)

    def test_unknown_formatter_and_argument_group(self) -> None:
        with self.assertRaises(AttributeError):
            self.fake.format("missing_formatter")
        with self.assertRaises(AttributeError):
            self.fake.parse("{{ pyint:missing_group }}")

    def test_invalid_dynamic_provider_name(self) -> None:
        with self.assertRaises(ValueError):
            DynamicProvider("__invalid", ["value"])

    def test_unique_sample_length_error(self) -> None:
        with self.assertRaises(ValueError):
            self.fake.random_elements(["only"], length=2, unique=True)

    def test_unique_non_callable_attribute_error(self) -> None:
        with self.assertRaises(TypeError):
            _ = self.fake.unique.random

    def test_invalid_seed_type(self) -> None:
        with self.assertRaises(TypeError):
            self.fake.seed_instance(object())

    def test_compose_example_builds_reproducible_csv(self) -> None:
        csv_text = build_event_csv(3)
        records = list(csv.DictReader(io.StringIO(csv_text)))

        self.assertEqual(csv.DictReader(io.StringIO(csv_text)).fieldnames, ["id", "email", "amount", "occurred_at"])
        self.assertEqual(len(records), 3)
        self.assertEqual(len({record["id"] for record in records}), 3)
        self.assertEqual(build_event_csv(3), csv_text)
        for record in records:
            self.assertGreater(Decimal(record["amount"]), 0)
            self.assertEqual(datetime.fromisoformat(record["occurred_at"]).year, 2024)

    def test_options_example_output(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            ex06_options.main()

        values = dict(line.split(": ", 1) for line in output.getvalue().splitlines())
        uniform_choices = ast.literal_eval(values["uniform_choices"])
        unique_sample = ast.literal_eval(values["unique_sample"])
        profile = ast.literal_eval(values["selected_profile"])
        excluded_values = ast.literal_eval(values["excluded_bool_uniqueness"])

        self.assertEqual(len(uniform_choices), 5)
        self.assertTrue(set(uniform_choices) <= {"small", "large"})
        self.assertEqual(len(unique_sample), len(set(unique_sample)))
        self.assertRegex(values["bounded_color"], r"^rgb\(\d+, \d+, \d+\)$")
        self.assertEqual(set(profile), {"job", "name"})
        self.assertTrue(all(isinstance(value, bool) for value in excluded_values))
        self.assertTrue(values["seeded_locale_name"])

    def test_locale_generation_matrix(self) -> None:
        cases = [("en_US", "name"), ("zh_CN", "address"), ("ja_JP", "name"), ("de_DE", "city")]
        for locale, formatter in cases:
            with self.subTest(locale=locale, formatter=formatter):
                fake = Faker(locale)
                fake.seed_instance(14)
                self.assertTrue(fake.format(formatter))

    def test_formatter_type_matrix(self) -> None:
        cases = [
            ("name", {}, str),
            ("random_int", {"min": 5, "max": 5}, int),
            ("boolean", {"chance_of_getting_true": 100}, bool),
            ("uuid4", {}, str),
            ("date_object", {}, date),
            ("pydecimal", {"left_digits": 2, "right_digits": 2}, Decimal),
        ]
        for formatter, kwargs, expected_type in cases:
            with self.subTest(formatter=formatter):
                self.assertIsInstance(self.fake.format(formatter, **kwargs), expected_type)

    def test_slugify_parameter_matrix(self) -> None:
        cases = [
            ("Hello, World!", {}, "hello-world"),
            ("北京 测试", {"allow_unicode": True}, "北京-测试"),
            ("Café.example", {"allow_dots": True}, "cafe.example"),
            ("Café", {}, "cafe"),
        ]
        for value, kwargs, expected in cases:
            with self.subTest(value=value, kwargs=kwargs):
                self.assertEqual(slugify(value, **kwargs), expected)


if __name__ == "__main__":
    unittest.main()
