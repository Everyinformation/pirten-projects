"""用 acapture 向异步函数传递位置参数和关键字参数。"""

import asyncio
import sys
from pathlib import Path


async def parse_number(text, *, base):
    await asyncio.sleep(0)  # 让出控制权，模拟异步等待。
    return int(text, base)


async def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from outcome import Error, Value, acapture

    hexadecimal = await acapture(parse_number, "2A", base=16)
    print(f"base=16 -> {hexadecimal!r}")
    assert isinstance(hexadecimal, Value) and hexadecimal.value == 42

    decimal = await acapture(parse_number, "2A", base=10)
    print(f"base=10 -> {decimal!r}")
    assert isinstance(decimal, Error) and isinstance(decimal.error, ValueError)


if __name__ == "__main__":
    asyncio.run(main())
