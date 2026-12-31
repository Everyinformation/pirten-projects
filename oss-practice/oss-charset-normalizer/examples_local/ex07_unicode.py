"""检测中文样本并查看 Unicode 区段信息。"""

from pathlib import Path
import sys

# 优先使用本项目的源码目录，避免调用环境中已安装的其他版本。
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from charset_normalizer import from_path
from charset_normalizer.utils import is_cjk, unicode_range


match = from_path(PROJECT_ROOT / "data" / "sample-chinese.txt").best()
if match is None:
    raise RuntimeError("无法识别中文样本")

text = str(match)
first_character = text[0]

print(f"encoding={match.encoding}")
print(f"language={match.language}")
print(f"coherence={match.percent_coherence}%")
print(f"alphabets={match.alphabets}")
print(f"first_character={first_character!r}")
print(f"first_character_is_cjk={is_cjk(first_character)}")
print(f"first_character_range={unicode_range(first_character)}")
