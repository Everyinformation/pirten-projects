"""Less common Factory Meta options and per-call sequence control."""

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


@dataclass
class Measurement:
    x: int
    y: int
    name: str


class MeasurementFactory(factory.Factory):
    class Meta:
        model = Measurement
        inline_args = ("x", "y")
        exclude = ("unit",)
        rename = {"label": "name"}

    x = factory.Sequence(lambda n: n)
    y = factory.LazyAttribute(lambda measurement: measurement.x * 2)
    label = "sample"
    unit = "px"


class StubSettingsFactory(factory.StubFactory):
    region = "local"
    enabled = True


def main():
    normal = MeasurementFactory.build()
    forced = MeasurementFactory.build(__sequence=42, label="forced")
    stub = StubSettingsFactory()

    print(f"normal: {normal!r}")
    print(f"forced sequence: {forced!r}")
    print(f"stub strategy: {type(stub).__name__}({stub.region!r}, {stub.enabled!r})")


if __name__ == "__main__":
    main()
