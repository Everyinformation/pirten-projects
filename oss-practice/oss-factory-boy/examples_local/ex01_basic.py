"""最基本的 factory_boy 用法。"""

import sys
import types
from dataclasses import dataclass
import importlib.metadata
from pathlib import Path


def _install_faker_import_stub():
    """Allow this dependency-free example to run in the source checkout.

    factory_boy imports its required Faker dependency at package import time.
    The project environment used for this exercise does not install dependencies,
    so provide only the symbols needed to import factory_boy.  The example does
    not use a Faker declaration.
    """
    faker_module = types.ModuleType("faker")
    faker_config = types.ModuleType("faker.config")

    class Faker:
        pass

    faker_module.Faker = Faker
    faker_config.DEFAULT_LOCALE = "en_US"
    faker_module.config = faker_config
    sys.modules["faker"] = faker_module
    sys.modules["faker.config"] = faker_config


def _install_local_metadata_stub():
    """Supply package metadata when running directly from this checkout."""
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
    _install_faker_import_stub()
    _install_local_metadata_stub()
    import factory


@dataclass
class User:
    username: str
    email: str


class UserFactory(factory.Factory):
    class Meta:
        model = User

    username = factory.Sequence(lambda n: f"user{n}")
    email = factory.LazyAttribute(lambda user: f"{user.username}@example.com")


def main():
    built = UserFactory.build()
    created = UserFactory.create(username="custom")
    stub = UserFactory.stub()

    print(f"build: {built!r}")
    print(f"create: {created!r}")
    print(f"stub: {stub.username!r}, {stub.email!r}")


if __name__ == "__main__":
    main()
