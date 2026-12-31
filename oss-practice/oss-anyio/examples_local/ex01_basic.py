from __future__ import annotations

import sys
from pathlib import Path

# 优先导入本仓库 src/ 下的 AnyIO。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import anyio


async def main() -> None:
    print("你好，AnyIO！")
    await anyio.sleep(0)
    print("协程恢复执行。")


if __name__ == "__main__":
    anyio.run(main)
