"""最基本的 charset-normalizer 用法。"""

from pathlib import Path
import sys

# 优先使用本项目的源码目录，避免调用环境中已安装的其他版本。
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from charset_normalizer import from_bytes


payload = "你好，世界！ Hello".encode("utf-8")
matches = from_bytes(payload)
best = matches.best()

if best is None:
    raise RuntimeError("没有找到可用的编码")

print(f"encoding={best.encoding}")
print(f"language={best.language}")
print(f"text={str(best)}")
