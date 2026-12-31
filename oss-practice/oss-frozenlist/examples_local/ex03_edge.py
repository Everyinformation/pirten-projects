from frozenlist import FrozenList


empty = FrozenList()
print(f"empty: {empty}, length={len(empty)}, frozen={empty.frozen}")
empty.freeze()
print(f"empty after freeze: {empty}, hashable={hash(empty) == hash(())}")

special = FrozenList(["line\nbreak", "雪", "quote: ' \" \\ "])
print(f"special characters: {special!r}")

for label, make_list in (
    ("non-iterable constructor", lambda: FrozenList(123)),
    ("empty index", lambda: empty[0]),
):
    try:
        make_list()
    except (IndexError, TypeError) as exc:
        print(f"{label}: {type(exc).__name__}: {exc}")
