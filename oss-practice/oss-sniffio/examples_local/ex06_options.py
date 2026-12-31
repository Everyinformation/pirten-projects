"""演示 ContextVar.get(default) 如何区分未设置和显式设置的 None。"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sniffio


async def main():
    library_var = sniffio.current_async_library_cvar
    fallback = "未设置"

    def show(label):
        marker = library_var.get(fallback)
        detected = sniffio.current_async_library()
        print(f"{label}：get(备用值)={marker}，检测结果={detected}")
        return marker, detected

    print("初始 get()：", library_var.get())
    initial = show("初始状态")
    assert initial == (fallback, "asyncio")

    for value in (None, "demo-lib"):
        token = library_var.set(value)
        try:
            result = show(f"set({value!r})")
            assert result == (value, "asyncio" if value is None else value)
        finally:
            library_var.reset(token)

    restored = show("重置后")
    assert restored == initial


if __name__ == "__main__":
    asyncio.run(main())
