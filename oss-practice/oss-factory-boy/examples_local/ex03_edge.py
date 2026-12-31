"""A few factory_boy edge cases and the exceptions they produce."""

import importlib.metadata
import sys
import types
from dataclasses import dataclass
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

from factory.errors import InvalidDeclarationError


@dataclass
class Message:
    title: str
    body: str
    token: str


class MessageFactory(factory.Factory):
    class Meta:
        model = Message

    title = "hello"
    body = "body"
    token = "token"


class EmptyIteratorFactory(MessageFactory):
    token = factory.Iterator([])


class MissingModelFactory(factory.Factory):
    pass


def main():
    special = MessageFactory.build(
        title="",
        body="  你好 / café 🚀  ",
        token="",
    )
    print(f"empty and special values: {special!r}")

    try:
        EmptyIteratorFactory.build()
    except StopIteration:
        print("empty iterator: StopIteration")

    try:
        MessageFactory.build(author__name="unknown")
    except InvalidDeclarationError as error:
        print(f"unknown nested override: {type(error).__name__}")

    try:
        MissingModelFactory.build()
    except factory.FactoryError as error:
        print(f"missing model: {type(error).__name__}: {error}")


if __name__ == "__main__":
    main()
