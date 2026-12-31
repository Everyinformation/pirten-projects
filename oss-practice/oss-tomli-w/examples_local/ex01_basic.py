"""用 tomli_w.dumps 将一个字典转换为 TOML 文本。"""

import sys
from pathlib import Path

# 优先导入本项目 src 目录中的 tomli_w。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import tomli_w


if __name__ == "__main__":
    config = {"title": "Demo", "enabled": True, "retries": 3}
    print(tomli_w.dumps(config), end="")
