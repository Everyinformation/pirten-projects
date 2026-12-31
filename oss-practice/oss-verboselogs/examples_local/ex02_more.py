"""通过 logging.getLogger() 获取 VerboseLogger，比较两个日志阈值。"""

import logging
import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import verboselogs


def main():
    logging.basicConfig(stream=sys.stdout, format="%(levelname)s: %(message)s")
    verboselogs.install()
    logger = logging.getLogger("demo.report")

    for level in (logging.VERBOSE, logging.WARNING):
        logger.setLevel(level)
        print(f"阈值为 {logging.getLevelName(level)}")
        logger.verbose("正在检查 %d 条记录", 3)
        logger.info("检查完成")
        logger.notice("已跳过 %d 条重复记录", 1)
        logger.success("已生成汇总报告")


if __name__ == "__main__":
    main()
