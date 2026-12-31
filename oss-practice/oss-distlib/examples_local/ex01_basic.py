"""A small, local-only introduction to distlib's version utilities."""

from pathlib import Path
import sys


# Make the example use the distlib package in this checkout when it is run as
# ``python3 examples_local/ex01_basic.py`` from the project root.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import distlib
from distlib.util import normalize_name, parse_requirement
from distlib.version import NormalizedMatcher


def main():
    requirement_text = "Demo_Pkg>=1.0"
    requirement = parse_requirement(requirement_text)
    matcher = NormalizedMatcher(requirement_text)

    print("distlib version:", distlib.__version__)
    print("normalized name:", normalize_name(requirement.name))
    print("parsed requirement:", requirement.requirement)
    print("matches 1.2.3:", matcher.match("1.2.3"))
    print("matches 0.9:", matcher.match("0.9"))


if __name__ == "__main__":
    main()
