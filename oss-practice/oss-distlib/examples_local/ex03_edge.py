"""Exercise a few parsing and validation edge cases in distlib."""

from pathlib import Path
import sys


# Prefer the distlib package in this checkout over an installed copy.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from distlib.markers import interpret
from distlib.util import normalize_name, parse_requirement
from distlib.version import NormalizedVersion


def show_result(label, function, value):
    try:
        result = function(value)
    except Exception as error:
        print("{} {!r} -> {}: {}".format(
            label, value, type(error).__name__, error
        ))
    else:
        print("{} {!r} -> {!r}".format(label, value, result))


def interpret_with_context(marker):
    return interpret(marker, {"python_version": "3.11"})


def main():
    show_result("empty requirement", parse_requirement, "")
    show_result("comment requirement", parse_requirement, "# comment")
    show_result("malformed requirement", parse_requirement, "bad requirement ???")

    show_result("special project name", normalize_name, "My_Pkg.Name--Extra")
    show_result("plus in project name", normalize_name, "pkg+meta")
    show_result("empty project name", normalize_name, "")

    show_result("invalid version", NormalizedVersion, "1..2")
    show_result("empty version", NormalizedVersion, "")

    show_result("empty marker", interpret_with_context, "")
    show_result("malformed marker", interpret_with_context, "python_version >=")


if __name__ == "__main__":
    main()
