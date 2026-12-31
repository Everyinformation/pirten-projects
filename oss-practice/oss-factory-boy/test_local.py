"""Local unittest coverage for the core factory_boy API."""

import dataclasses
import datetime
import importlib.metadata
import json
import sys
import types
import unittest
import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import List, Optional


CHECKOUT_ROOT = str(Path(__file__).resolve().parent)
if CHECKOUT_ROOT not in sys.path:
    sys.path.insert(0, CHECKOUT_ROOT)


def _install_import_fallbacks():
    """Import the checkout even when optional exercise dependencies are absent."""
    faker_module = types.ModuleType("faker")
    faker_config = types.ModuleType("faker.config")

    class Faker:
        pass

    faker_module.Faker = Faker
    faker_config.DEFAULT_LOCALE = "en_US"
    faker_module.config = faker_config
    sys.modules["faker"] = faker_module
    sys.modules["faker.config"] = faker_config

    original_version = importlib.metadata.version

    def version(name):
        if name == "factory_boy":
            return "0+local"
        return original_version(name)

    importlib.metadata.version = version


try:
    import factory
except ModuleNotFoundError as error:
    if error.name != "faker":
        raise
    _install_import_fallbacks()
    import factory

from factory.errors import InvalidDeclarationError, UnsupportedStrategy
from factory.base import StubObject
from examples_local.ex05_compose import AuditEventFactory
from examples_local.ex06_options import MeasurementFactory, StubSettingsFactory


@dataclass
class User:
    username: str
    email: str


class UserFactory(factory.Factory):
    class Meta:
        model = User

    username = factory.Sequence(lambda n: f"user{n}")
    email = factory.LazyAttribute(lambda user: f"{user.username}@example.test")


class EmptyIteratorFactory(UserFactory):
    username = factory.Iterator([])


@dataclass
class Address:
    city: str
    country: str


@dataclass
class Order:
    address: Address
    status: str
    note: Optional[str]


class AddressFactory(factory.Factory):
    class Meta:
        model = Address

    city = "Paris"
    country = "FR"


class OrderFactory(factory.Factory):
    class Meta:
        model = Order

    address = factory.SubFactory(AddressFactory)
    status = "pending"
    note = factory.Maybe(
        "include_note",
        yes_declaration="created for a test",
        no_declaration=None,
    )

    class Params:
        include_note = False
        priority = factory.Trait(status="priority")


@dataclass
class Basket:
    name: str
    tags: List[str] = field(default_factory=list)


class BasketFactory(factory.Factory):
    class Meta:
        model = Basket

    name = "basket"
    tags = factory.LazyFunction(list)

    @factory.post_generation
    def add_tags(basket, create, extracted, **kwargs):
        basket.tags.extend(extracted or [])
        basket.tags.extend(kwargs.get("extra", []))


class MissingModelFactory(factory.Factory):
    pass


class FactoryCoreTests(unittest.TestCase):
    def test_build_create_stub_and_batch(self):
        UserFactory.reset_sequence()

        built = UserFactory.build()
        created = UserFactory.create(username="custom")
        stub = UserFactory.stub()
        batch = UserFactory.build_batch(2)

        self.assertEqual(built, User("user0", "user0@example.test"))
        self.assertEqual(created, User("custom", "custom@example.test"))
        self.assertEqual((stub.username, stub.email), ("user2", "user2@example.test"))
        self.assertEqual(len(batch), 2)
        self.assertTrue(all(isinstance(item, User) for item in batch))

    def test_sequence_reset(self):
        UserFactory.reset_sequence()
        self.assertEqual(UserFactory.build().username, "user0")

        UserFactory.reset_sequence(10)
        self.assertEqual(UserFactory.build().username, "user10")

    def test_empty_none_and_extreme_values(self):
        empty = UserFactory.build(username="", email="")
        none_value = UserFactory.build(username=None, email=None)
        empty_batch = UserFactory.build_batch(0)
        extreme = UserFactory.build(__sequence=10 ** 12)
        no_address = OrderFactory.build(address=None, include_note=None)

        self.assertEqual(empty, User("", ""))
        self.assertEqual(none_value, User(None, None))
        self.assertEqual(empty_batch, [])
        self.assertEqual(extreme.username, "user1000000000000")
        self.assertIsNone(no_address.address)
        self.assertIsNone(no_address.note)

    def test_empty_iterator_raises_stop_iteration(self):
        with self.assertRaises(StopIteration):
            EmptyIteratorFactory.build()

    def test_subfactory_params_trait_maybe_and_nested_override(self):
        order = OrderFactory.build(
            address__city="Tokyo",
            address__country="JP",
            include_note=True,
            priority=True,
        )

        self.assertEqual(order.address, Address("Tokyo", "JP"))
        self.assertEqual(order.status, "priority")
        self.assertEqual(order.note, "created for a test")

    def test_post_generation_receives_extracted_and_nested_values(self):
        basket = BasketFactory.build(
            add_tags=["featured"],
            add_tags__extra=["spring"],
        )

        self.assertEqual(basket.tags, ["featured", "spring"])

    def test_invalid_declarations_raise_documented_errors(self):
        with self.assertRaises(InvalidDeclarationError):
            UserFactory.build(profile__name="unknown")

        with self.assertRaisesRegex(factory.FactoryError, "Cannot generate instances of abstract factory"):
            MissingModelFactory.build()

    def test_invalid_strategy_is_rejected(self):
        with self.assertRaises(AssertionError):
            UserFactory.generate("invalid")

        with self.assertRaises(AssertionError):
            UserFactory.generate_batch("invalid", 1)

    def test_stub_create_rejects_unsupported_strategy(self):
        with self.assertRaises(UnsupportedStrategy):
            factory.StubFactory.create()

    def test_descendant_cannot_reset_shared_sequence_without_force(self):
        class ChildUserFactory(UserFactory):
            pass

        UserFactory.reset_sequence()
        with self.assertRaisesRegex(ValueError, "descendant factory"):
            ChildUserFactory.reset_sequence()

    def test_invalid_declaration_arguments_are_rejected(self):
        with self.assertRaises(ValueError):
            factory.SubFactory("not-a-qualified-path")

        with self.assertRaises(InvalidDeclarationError):
            factory.PostGenerationMethodCall("save", "first", "second")

    def test_ex05_standard_library_types_and_json_serialization(self):
        AuditEventFactory.reset_sequence()
        events = AuditEventFactory.build_batch(2)

        self.assertEqual([type(event.event_id) for event in events], [uuid.UUID] * 2)
        self.assertEqual(
            [event.created_at for event in events],
            [datetime.datetime(2024, 1, 2, 3, 4, 5, tzinfo=datetime.timezone.utc)] * 2,
        )
        self.assertEqual([event.amount for event in events], [Decimal("12.50")] * 2)
        self.assertEqual(
            [event.payload["event_id"] for event in events],
            [str(event.event_id) for event in events],
        )

        serialized = json.dumps(
            [dataclasses.asdict(event) for event in events],
            default=str,
            sort_keys=True,
        )
        decoded = json.loads(serialized)
        self.assertEqual(len(decoded), 2)
        self.assertEqual(decoded[0]["amount"], "12.50")
        self.assertEqual(decoded[0]["payload"]["kind"], "created")

    def test_ex06_meta_options_and_stub_strategy(self):
        MeasurementFactory.reset_sequence()
        normal = MeasurementFactory.build(label="renamed")
        forced = MeasurementFactory.build(__sequence=7)
        stub = StubSettingsFactory()

        self.assertEqual(normal.x, 0)
        self.assertEqual(normal.y, 0)
        self.assertEqual(normal.name, "renamed")
        self.assertFalse(hasattr(normal, "unit"))
        self.assertEqual((forced.x, forced.y, forced.name), (7, 14, "sample"))
        self.assertIsInstance(stub, StubObject)
        self.assertEqual((stub.region, stub.enabled), ("local", True))


if __name__ == "__main__":
    unittest.main()
