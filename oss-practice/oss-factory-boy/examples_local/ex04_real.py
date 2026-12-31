"""A small, deterministic e-commerce order scenario."""

import importlib.metadata
import sys
import types
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path


def _install_import_fallbacks():
    """Keep this source-checkout example runnable without installed dependencies."""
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
class Customer:
    username: str
    email: str


@dataclass
class Product:
    sku: str
    name: str
    unit_price: Decimal


@dataclass
class OrderItem:
    product: Product
    quantity: int
    line_total: Decimal


@dataclass
class Order:
    number: str
    customer: Customer
    status: str
    items: list = field(default_factory=list)
    total: Decimal = Decimal("0")


class CustomerFactory(factory.Factory):
    class Meta:
        model = Customer

    username = factory.Sequence(lambda n: f"customer{n}")
    email = factory.LazyAttribute(lambda customer: f"{customer.username}@example.test")


class ProductFactory(factory.Factory):
    class Meta:
        model = Product

    sku = factory.Sequence(lambda n: f"SKU-{n:03d}")
    name = factory.Sequence(lambda n: f"Widget {n}")
    unit_price = Decimal("19.90")


class OrderItemFactory(factory.Factory):
    class Meta:
        model = OrderItem

    product = factory.SubFactory(ProductFactory)
    quantity = 1
    line_total = factory.LazyAttribute(lambda item: item.product.unit_price * item.quantity)


class OrderFactory(factory.Factory):
    class Meta:
        model = Order

    number = factory.Sequence(lambda n: f"ORD-{n:04d}")
    customer = factory.SubFactory(CustomerFactory)
    status = "pending"
    items = factory.LazyFunction(list)
    total = Decimal("0")

    class Params:
        priority = factory.Trait(status="priority")

    @factory.post_generation
    def line_items(order, create, extracted, **kwargs):
        count = extracted if extracted is not None else 1
        build_item = OrderItemFactory.create if create else OrderItemFactory.build
        order.items = [build_item(**kwargs) for _ in range(count)]
        order.total = sum((item.line_total for item in order.items), Decimal("0"))


def main():
    order = OrderFactory.build(
        customer__username="checkout-user",
        priority=True,
        line_items=2,
        line_items__quantity=2,
    )

    print(f"order: {order!r}")
    print(f"item count: {len(order.items)}")
    print(f"total: {order.total}")


if __name__ == "__main__":
    main()
