from frozenlist import FrozenList


items = FrozenList([1, 2])
print(f"created: {items}, frozen={items.frozen}")

items.append(3)
print(f"after append: {items}")

items.freeze()
print(f"after freeze: {items}, frozen={items.frozen}")
print(f"hashable: {hash(items) == hash(tuple(items))}")

try:
    items.append(4)
except RuntimeError as exc:
    print(f"append after freeze: {type(exc).__name__}: {exc}")
