"""用 Coverage.py 观察一次函数调用执行了哪些行。"""

import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve()
ROOT = SCRIPT.parents[1]
sys.path.insert(0, str(ROOT))
import coverage

if Path(coverage.__file__).resolve() != ROOT / "coverage" / "__init__.py":
    raise ImportError("未加载当前项目的 coverage 包")


def clamp(x: int) -> int:
    if x < 0:
        x = 0
    return x


def main() -> None:
    # 使用纯 Python 追踪器，数据仅保存在内存中。
    cov = coverage.Coverage(config_file=False, data_file=None, timid=True)
    with cov.collect():
        result = clamp(3)

    print(f"clamp(3) = {result}")
    lines = cov.get_data().lines(str(SCRIPT))
    print("实际执行的行号：", sorted(lines or []))
    cov.report(morfs=[str(SCRIPT)], show_missing=True)


if __name__ == "__main__":
    main()
