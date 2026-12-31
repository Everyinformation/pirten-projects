"""Use distribution metadata with extras and environment markers."""

from pathlib import Path
import sys


# Prefer the distlib package in this checkout over an installed copy.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from distlib.markers import interpret
from distlib.metadata import Metadata


def main():
    metadata = Metadata(
        mapping={
            "metadata_version": "2.0",
            "name": "demo-package",
            "version": "1.2.3",
            "summary": "A local distlib example",
            "run_requires": [
                {"requires": ["core-lib>=1"]},
                {
                    "requires": ["modern-lib"],
                    "environment": "python_version >= '3.8'",
                },
                {"requires": ["feature-lib"], "extra": "feature"},
            ],
        }
    )
    metadata.validate()

    def selected_requirements(extras, python_version):
        environment = {"python_version": python_version}
        return metadata.get_requirements(
            metadata.run_requires, extras=extras, env=environment
        )

    print("name and version:", metadata.name_and_version)
    print("default requirements on Python 3.11:",
          selected_requirements([], "3.11"))
    print("feature requirements on Python 3.11:",
          selected_requirements(["feature"], "3.11"))
    print("feature requirements on Python 3.7:",
          selected_requirements(["feature"], "3.7"))
    print("marker on Python 3.7:",
          interpret("python_version >= '3.8'", {"python_version": "3.7"}))


if __name__ == "__main__":
    main()
