"""用 tomli_w.dump 将多行字符串和数组写入二进制流。"""

import sys
from io import BytesIO
from pathlib import Path

# 优先导入本项目 src 目录中的 tomli_w。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import tomli_w


if __name__ == "__main__":
    config = {
        "description": "本地预览\n自动刷新",
        "formats": ["html", "pdf"],
    }
    buffer = BytesIO()
    tomli_w.dump(config, buffer, indent=2, multiline_strings=True)
    print(buffer.getvalue().decode("utf-8"), end="")
