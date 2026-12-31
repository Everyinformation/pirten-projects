"""用函数级覆盖率检查网店结算时的运费规则。"""

import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

SCRIPT = Path(__file__).resolve()
ROOT = SCRIPT.parents[1]
sys.path.insert(0, str(ROOT))
import coverage

if Path(coverage.__file__).resolve() != ROOT / "coverage" / "__init__.py":
    raise ImportError("未加载当前项目的 coverage 包")


def shipping_fee(subtotal: int, *, express: bool) -> int:
    """金额单位为分。普通配送满 99 元免运费，加急配送固定收 15 元。"""
    if express:
        return 1500
    if subtotal >= 9900:
        return 0
    return 600


def check_order(cov: coverage.Coverage, subtotal: int, *, express: bool, expected: int) -> None:
    with cov.collect():
        fee = shipping_fee(subtotal, express=express)
    delivery = "加急" if express else "普通"
    assert fee == expected, f"{delivery}配送应收 {expected} 分，实际收取 {fee} 分"
    print(f"{delivery}配送，商品 {subtotal / 100:.2f} 元，运费 {fee / 100:.2f} 元")


def show_coverage(cov: coverage.Coverage) -> None:
    # 在内存中读取 JSON 报告，只统计运费函数，排除测试和报告代码。
    output = io.StringIO()
    with redirect_stdout(output):
        cov.json_report(morfs=[str(SCRIPT)], outfile="-")
    (file_report,) = json.loads(output.getvalue())["files"].values()
    function = file_report["functions"][shipping_fee.__name__]
    counts = function["summary"]
    print(
        f"shipping_fee 累计覆盖率 {counts['percent_covered']:.1f}%"
        f"（语句 {counts['covered_lines']}/{counts['num_statements']}，"
        f"分支 {counts['covered_branches']}/{counts['num_branches']}）"
    )
    print(f"未覆盖行：{function['missing_lines']}")


def main() -> None:
    cov = coverage.Coverage(branch=True, config_file=False, data_file=None, timid=True)
    check_order(cov, 9899, express=False, expected=600)
    check_order(cov, 9900, express=False, expected=0)
    show_coverage(cov)

    # 同样满 99 元，选择加急时仍需支付运费。
    check_order(cov, 9900, express=True, expected=1500)
    show_coverage(cov)


if __name__ == "__main__":
    main()
