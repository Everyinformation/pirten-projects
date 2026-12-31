"""将中文、重音字符和表情符号写入内存中的 UTF-8 日志。"""

import io
import logging
import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import verboselogs


def log_text(text):
    logger = verboselogs.VerboseLogger("多语言", level=verboselogs.VERBOSE)
    logger.propagate = False
    buffer = io.BytesIO()
    with io.TextIOWrapper(buffer, encoding="utf-8", newline="\n") as stream:
        handler = logging.StreamHandler(stream)
        handler.setFormatter(logging.Formatter("%(levelname)s [%(name)s] %(message)s"))
        logger.addHandler(handler)

        logger.verbose("原文：%s", text)
        logger.notice(
            "原文有 %d 个码点，UTF-8 编码占 %d 字节",
            len(text),
            len(text.encode("utf-8")),
        )
        stream.flush()
        return buffer.getvalue()


if __name__ == "__main__":
    data = log_text("中文 Café 🌍")
    print(data.decode("utf-8"), end="")
