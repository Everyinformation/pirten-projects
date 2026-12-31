"""验证 sniffio 原样保留中文和不同 Unicode 规范化形式的库名标记。"""

import asyncio
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sniffio


def read_marker(name):
    library_var = sniffio.current_async_library_cvar
    token = library_var.set(name)
    try:
        detected = sniffio.current_async_library()
        assert detected == name
        return detected
    finally:
        library_var.reset(token)


async def main():
    name = "异步库-Café"
    composed = read_marker(unicodedata.normalize("NFC", name))
    decomposed = read_marker(unicodedata.normalize("NFD", name))
    print(f"NFC：{composed}（{len(composed)} 个码点）")
    print(f"NFD：{decomposed}（{len(decomposed)} 个码点）")

    normalized = unicodedata.normalize("NFC", decomposed)
    assert composed != decomposed
    assert composed == normalized
    print("直接比较：", composed == decomposed)
    print("统一为 NFC 后比较：", composed == normalized)

    restored = sniffio.current_async_library()
    assert restored == "asyncio"
    print("重置后：", restored)


if __name__ == "__main__":
    asyncio.run(main())
