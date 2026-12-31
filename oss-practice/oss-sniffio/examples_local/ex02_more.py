"""用上下文变量临时指定 sniffio 返回的异步库名。"""

import asyncio
import sys
from pathlib import Path

# 直接运行脚本时，优先导入本仓库中的 sniffio。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sniffio


async def main():
    library_var = sniffio.current_async_library_cvar
    before = sniffio.current_async_library()
    assert before == "asyncio"
    print("设置前：", before)

    token = library_var.set("demo-lib")
    try:
        during = sniffio.current_async_library()
        assert during == "demo-lib"
        print("设置后：", during)
    finally:
        library_var.reset(token)

    after = sniffio.current_async_library()
    assert after == before
    print("重置后：", after)


if __name__ == "__main__":
    asyncio.run(main())
