"""用本地的 verboselogs 输出四种自定义级别的日志。"""

import logging
import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import verboselogs


def main():
    logging.basicConfig(stream=sys.stdout, format="%(levelname)s: %(message)s")
    logger = verboselogs.VerboseLogger("demo")
    logger.setLevel(verboselogs.SPAM)

    numbers = [1, 2, 3]
    logger.spam("输入数据为 %s", numbers)
    logger.verbose("正在对 %d 个数求和", len(numbers))
    logger.notice("计算结果为 %d", sum(numbers))
    logger.success("计算完成")


if __name__ == "__main__":
    main()
