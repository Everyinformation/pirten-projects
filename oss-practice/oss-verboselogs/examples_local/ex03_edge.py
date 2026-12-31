"""观察空消息、特殊字符和级别名称大小写的处理方式。"""

import logging
import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import verboselogs


def main():
    # 用方括号标出消息边界，便于看清空字符串。
    logging.basicConfig(stream=sys.stdout, format="%(levelname)s: [%(message)s]")
    logger = verboselogs.VerboseLogger("demo.edge")
    logger.setLevel("VERBOSE")

    logger.verbose("")
    logger.notice("进度 %d%% %s", 100, "✓")

    try:
        logger.setLevel("verbose")
    except ValueError as exc:
        print(f"ValueError: {exc}")

    logger.verbose("当前阈值为 %s", logging.getLevelName(logger.level))


if __name__ == "__main__":
    main()
