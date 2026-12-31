"""Compose factory_boy declarations with Python's standard library."""

import dataclasses
import datetime
import importlib.metadata
import json
import sys
import types
import uuid
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Dict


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
class AuditEvent:
    event_id: uuid.UUID
    created_at: datetime.datetime
    amount: Decimal
    payload: Dict[str, str]


class AuditEventFactory(factory.Factory):
    class Meta:
        model = AuditEvent

    event_id = factory.Sequence(
        lambda n: uuid.uuid5(uuid.NAMESPACE_URL, f"https://example.test/events/{n}")
    )
    created_at = factory.LazyFunction(
        lambda: datetime.datetime(2024, 1, 2, 3, 4, 5, tzinfo=datetime.timezone.utc)
    )
    amount = Decimal("12.50")
    payload = factory.LazyAttribute(
        lambda event: {"event_id": str(event.event_id), "kind": "created"}
    )


def main():
    events = AuditEventFactory.build_batch(2)
    serialized = json.dumps(
        [dataclasses.asdict(event) for event in events],
        default=str,
        sort_keys=True,
    )

    print(f"id types: {[type(event.event_id).__name__ for event in events]}")
    print(f"json: {serialized}")


if __name__ == "__main__":
    main()
