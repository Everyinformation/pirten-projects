"""比较两次调用后的累计行覆盖和分支覆盖。"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import coverage

if Path(coverage.__file__).resolve() != ROOT / "coverage" / "__init__.py":
    raise ImportError("未加载当前项目的 coverage 包")

from examples_local import ex01_basic


def main() -> None:
    cov = coverage.Coverage(
        branch=True,
        include=[ex01_basic.__file__],
        config_file=False,
        data_file=None,
        timid=True,
    )

    # 复用同一个实例，第二次采集会保留第一次的记录。
    for x in (-1, 3):
        with cov.collect():
            result = ex01_basic.clamp(x)

        lines = sorted(cov.get_data().lines(ex01_basic.__file__) or [])
        stats = cov.branch_stats(ex01_basic)
        print(f"clamp({x}) = {result}")
        print(f"累计执行行号：{lines}")
        for line in lines:
            if line in stats:
                total, taken = stats[line]
                print(f"第 {line} 行已走分支：{taken}/{total}")


if __name__ == "__main__":
    main()
