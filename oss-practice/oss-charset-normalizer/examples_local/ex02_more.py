"""使用 from_path 和候选编码限制的示例。"""

from pathlib import Path
import sys

# 优先使用本项目的源码目录，避免调用环境中已安装的其他版本。
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from charset_normalizer import from_path


matches = from_path(
    PROJECT_ROOT / "README.md",
    cp_isolation=["utf_8"],
    threshold=0.3,
    preemptive_behaviour=False,
)
best = matches.best()

if best is None:
    raise RuntimeError("没有找到可用的编码")

print(f"encoding={best.encoding}")
print(f"candidate_count={len(matches)}")
print(f"chaos={best.percent_chaos}%")
print(f"text_prefix={str(best)[:40]!r}")
