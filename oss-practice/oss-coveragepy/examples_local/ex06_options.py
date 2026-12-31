"""只运行一次运费测试，按测试上下文生成不同的覆盖率报告。"""

import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import coverage

if Path(coverage.__file__).resolve() != ROOT / "coverage" / "__init__.py":
    raise ImportError("未加载当前项目的 coverage 包")

from examples_local import ex04_real
from examples_local.ex05_compose import ShippingFeeTests


def show_report(cov: coverage.Coverage, title: str, patterns: list[str] | None) -> None:
    output = io.StringIO()
    with redirect_stdout(output):
        cov.json_report(
            morfs=[ex04_real],
            outfile="-",
            contexts=patterns,  # 按正则表达式筛选本次报告使用的记录。
            show_contexts=True,  # 在 JSON 中保留每行对应的测试名称。
        )
    (file_report,) = json.loads(output.getvalue())["files"].values()
    fee = file_report["functions"]["shipping_fee"]
    percent = fee["summary"]["percent_covered_display"]
    print(f"{title}：覆盖率 {percent}%，未覆盖行 {fee['missing_lines']}")
    for line in fee["executed_lines"]:
        labels = fee["contexts"][str(line)]  # JSON 对象的键是字符串。
        tests = sorted(label.rsplit(".", 1)[-1] for label in labels)
        print(f"  第 {line} 行：{', '.join(tests)}")


def main() -> None:
    cov = coverage.Coverage(
        include=[ex04_real.__file__],
        branch=True,
        timid=True,
        config_file=False,
        data_file=None,
    )
    cov.set_option("run:dynamic_context", "test_function")
    cov.set_option("report:precision", 1)

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ShippingFeeTests)
    log = io.StringIO()
    with cov.collect():
        result = unittest.TextTestRunner(stream=log).run(suite)
    if not result.wasSuccessful():
        raise SystemExit(log.getvalue())

    show_report(cov, "普通配送", [r"\.test_standard$", r"\.test_free$"])
    show_report(cov, "加急配送", [r"\.test_express$"])
    show_report(cov, "全部测试", None)


if __name__ == "__main__":
    main()
