"""演示在异步任务之外调用 current_async_library() 的结果。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入本仓库中的 sniffio。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sniffio


def main():
    try:
        library = sniffio.current_async_library()
    except sniffio.AsyncLibraryNotFoundError as exc:
        print(f"{type(exc).__name__}: {exc}")
    else:
        raise AssertionError(f"预期抛出 AsyncLibraryNotFoundError，实际返回 {library!r}")


if __name__ == "__main__":
    main()
