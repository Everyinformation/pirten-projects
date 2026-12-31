"""在 asyncio 协程中识别当前异步库。"""

import asyncio
import sys
from pathlib import Path

# 直接运行脚本时，优先导入本仓库中的 sniffio。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sniffio


async def main():
    print("当前异步库是", sniffio.current_async_library())


if __name__ == "__main__":
    asyncio.run(main())
