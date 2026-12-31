"""Unicode and Chinese text values in factory declarations."""

import importlib.metadata
import json
import sys
import types
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List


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
class Profile:
    display_name: str
    greeting: str
    tags: List[str]


class ProfileFactory(factory.Factory):
    class Meta:
        model = Profile

    display_name = factory.Sequence(lambda n: f"用户 {n} · 東京")
    greeting = factory.LazyAttribute(lambda profile: f"你好，{profile.display_name}！🌏")
    tags = ["中文", "日本語", "한국어", "English", "🚀"]


def main():
    profiles = ProfileFactory.build_batch(2)
    serialized = json.dumps(
        [asdict(profile) for profile in profiles],
        ensure_ascii=False,
        sort_keys=True,
    )

    print(f"names: {[profile.display_name for profile in profiles]}")
    print(f"greeting: {profiles[0].greeting}")
    print(f"json: {serialized}")


if __name__ == "__main__":
    main()
