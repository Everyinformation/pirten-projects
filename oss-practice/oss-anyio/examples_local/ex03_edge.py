from __future__ import annotations

import math
import sys
from pathlib import Path

# 优先导入本仓库 src/ 下的 AnyIO。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import anyio


async def main() -> None:
    for delay in (0, -1, math.nan):
        try:
            await anyio.sleep(delay)
        except ValueError as exc:
            print(f"sleep({delay}) -> {type(exc).__name__}: {exc}")
        else:
            print(f"sleep({delay}) -> 正常返回")


if __name__ == "__main__":
    anyio.run(main)
