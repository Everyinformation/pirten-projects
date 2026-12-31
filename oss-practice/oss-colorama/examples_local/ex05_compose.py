"""用 json 解析模拟库存记录，用 logging 和 Colorama 输出分级日志。"""

import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from colorama import AnsiToWin32, Fore, Style


class LevelFormatter(logging.Formatter):
    COLORS = {
        logging.INFO: Fore.GREEN,
        logging.WARNING: Fore.YELLOW,
        logging.ERROR: Fore.RED,
    }

    def format(self, record):
        label = f"[{record.levelname}]"
        color = self.COLORS.get(record.levelno)
        if color:
            label = color + label + Style.RESET_ALL
        return f"{label} {super().format(record)}"


def check_stock(lines, logger):
    for number, line in enumerate(lines, start=1):
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            logger.error("第 %d 行 JSON 格式错误", number)
            continue

        stock = item.get("stock") if isinstance(item, dict) else None
        if type(stock) is not int or stock < 0:
            logger.error("第 %d 行库存必须是非负整数", number)
        elif stock == 0:
            logger.warning("第 %d 行库存不足，需补货", number)
        else:
            logger.info("第 %d 行库存 %d 件", number, stock)


if __name__ == "__main__":
    # 只包装日志输出流，让重定向后的日志保留纯文本。
    handler = logging.StreamHandler(AnsiToWin32(sys.stdout).stream)
    handler.setFormatter(LevelFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[handler])

    samples = [
        '{"stock": 12}',
        '{"stock": 0}',
        '{"stock": }',
        '{"stock": -1}',
        '{"stock": 5}',
    ]
    check_stock(samples, logging.getLogger("inventory"))
