"""用 sniffio 为标准库 logging 的每条日志标注运行环境。"""

import asyncio
import logging
import sys
from pathlib import Path

# 直接运行脚本时，优先导入本仓库中的 sniffio。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sniffio


class AsyncLibraryFilter(logging.Filter):
    def filter(self, record):
        try:
            record.library = sniffio.current_async_library()
        except sniffio.AsyncLibraryNotFoundError:
            record.library = "sync"
        return True


async def process_batch(logger, quantities):
    logger.info("收到 %d 条入库记录", len(quantities))
    await asyncio.sleep(0)
    logger.info("入库总数为 %d 件", sum(quantities))


if __name__ == "__main__":
    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(AsyncLibraryFilter())
    handler.setFormatter(logging.Formatter("%(levelname)s [%(library)s] %(message)s"))

    logger = logging.getLogger("inventory")
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)

    logger.info("开始处理入库记录")
    asyncio.run(process_batch(logger, [12, 5, 8, 3]))
    logger.info("处理完成")
