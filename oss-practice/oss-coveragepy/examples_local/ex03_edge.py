"""用内存中的 CoverageData 区分空输入、空记录和无效写入。"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import coverage
from coverage.exceptions import DataError

if Path(coverage.__file__).resolve() != ROOT / "coverage" / "__init__.py":
    raise ImportError("未加载当前项目的 coverage 包")


def main() -> None:
    data = coverage.CoverageData(no_disk=True)
    filename = "示例/计算 [1].py"  # 仅作数据键，不需要创建文件。

    # 保留 None 和 [] 的区别，避免用 “or []” 合并两种结果。
    data.add_lines({})
    print(f"空映射，文件未登记：{data.lines(filename)}")

    data.add_lines({filename: []})
    print(f"文件已登记，行号为空：{data.lines(filename)}")

    data.add_lines({filename: [4, 2, 4]})
    print(f"已登记文件：{sorted(data.measured_files())}")

    # 同一份数据只能选择行或弧中的一种存储方式。
    try:
        data.add_arcs({filename: [(2, 4)]})
    except DataError as exc:
        print(f"混写行和弧时捕获 {type(exc).__name__}: {exc}")
    else:
        raise AssertionError("混写行和弧应引发 DataError")

    lines = data.lines(filename)
    assert lines is not None and sorted(lines) == [2, 4]
    print(f"异常后保留的行号：{sorted(lines)}")


if __name__ == "__main__":
    main()
