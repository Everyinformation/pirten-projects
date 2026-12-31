"""展示较少使用的检测参数及其组合效果。"""

from pathlib import Path
import sys

# 优先使用本项目的源码目录，避免调用环境中已安装的其他版本。
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from charset_normalizer import from_bytes


payload = (PROJECT_ROOT / "data" / "sample-french.txt").read_bytes()
common_options = {
    "cp_isolation": ["utf_8"],
    "steps": 5,
    "chunk_size": 512,
    "threshold": 0.2,
    "preemptive_behaviour": False,
    "enable_fallback": False,
}

strict_match = from_bytes(
    payload, language_threshold=1.0, **common_options
).best()
relaxed_match = from_bytes(
    payload, language_threshold=0.01, **common_options
).best()
excluded_matches = from_bytes(
    payload,
    cp_isolation=["utf_8"],
    cp_exclusion=["utf_8"],
    enable_fallback=False,
)

if strict_match is None or relaxed_match is None:
    raise RuntimeError("参数组合没有返回 UTF-8 结果")

print(f"strict_language={strict_match.language}")
print(f"strict_coherence={strict_match.percent_coherence}%")
print(f"relaxed_language={relaxed_match.language}")
print(f"relaxed_coherence={relaxed_match.percent_coherence}%")
print(f"excluded_count={len(excluded_matches)}")
