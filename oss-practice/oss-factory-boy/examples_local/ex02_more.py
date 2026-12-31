"""SubFactory, Params, Trait and Maybe used together."""

import importlib.metadata
import sys
import types
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


def _install_import_fallbacks():
    """Keep this example runnable without installing project dependencies."""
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


checkout_root = str(Path(__file__).resolve().parents[1])
if checkout_root not in sys.path:
    sys.path.insert(0, checkout_root)

try:
    import factory
except ModuleNotFoundError as error:
    if error.name != "faker":
        raise
    _install_import_fallbacks()
    import factory


@dataclass
class Address:
    city: str
    country: str
    code: str


@dataclass
class Order:
    number: int
    address: Address
    status: str
    note: Optional[str]


class AddressFactory(factory.Factory):
    class Meta:
        model = Address

    city = "Paris"
    country = "FR"
    code = factory.Sequence(lambda n: f"A{n:03d}")


class OrderFactory(factory.Factory):
    class Meta:
        model = Order

    number = factory.Sequence(lambda n: n + 1)
    address = factory.SubFactory(AddressFactory)
    status = "pending"
    note = factory.Maybe(
        "include_note",
        yes_declaration="created for the example",
        no_declaration=None,
    )

    class Params:
        include_note = False
        priority = factory.Trait(status="priority")


def main():
    custom_address = OrderFactory.build(
        address__city="Sydney",
        address__country="AU",
        include_note=True,
    )
    priority_order = OrderFactory.build(
        address__country="CA",
        priority=True,
    )

    print(f"custom address: {custom_address!r}")
    print(f"priority order: {priority_order!r}")


if __name__ == "__main__":
    main()
