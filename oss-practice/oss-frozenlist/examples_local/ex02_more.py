from copy import copy

from frozenlist import PyFrozenList


source = (color for color in ("red", "green", "blue"))
items = PyFrozenList(source)
print(f"from iterable: {items}")

items[1] = "lime"
print(f"after index assignment: {items}")
print(f"slice: {items[0:2]!r}")

clone = copy(items)
clone.append("yellow")
print(f"original: {items}")
print(f"copy after append: {clone}")

items.freeze()
print(f"frozen states: original={items.frozen}, copy={clone.frozen}")
