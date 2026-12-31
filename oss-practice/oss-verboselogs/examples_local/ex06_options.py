"""用 extra 添加批次号，用 stacklevel 选择日志显示的调用位置。"""

import logging
import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import verboselogs


def log_progress(logger, batch):
    # 对同一次调用比较三个层级：notice、log_progress、main。
    for depth in (1, 2, 3):
        logger.notice(
            "开始处理（stacklevel=%d）",
            depth,
            extra={"batch": batch},
            stacklevel=depth,
        )


def main():
    logging.basicConfig(
        stream=sys.stdout,
        format="%(levelname)s [批次 %(batch)s] %(filename)s / %(funcName)s：%(message)s",
    )
    logger = verboselogs.VerboseLogger("demo.options")
    logger.setLevel(verboselogs.NOTICE)
    log_progress(logger, batch="B01")


if __name__ == "__main__":
    main()
