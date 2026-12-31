"""组合 unittest、coverage 和 linecache，查看每行运费代码由哪些测试执行。"""

import io
import linecache
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import coverage

if Path(coverage.__file__).resolve() != ROOT / "coverage" / "__init__.py":
    raise ImportError("未加载当前项目的 coverage 包")

from examples_local import ex04_real


class ShippingFeeTests(unittest.TestCase):
    def test_standard(self) -> None:
        self.assertEqual(ex04_real.shipping_fee(9899, express=False), 600)

    def test_free(self) -> None:
        self.assertEqual(ex04_real.shipping_fee(9900, express=False), 0)

    def test_express(self) -> None:
        self.assertEqual(ex04_real.shipping_fee(9900, express=True), 1500)


def main() -> None:
    filename = ex04_real.__file__
    cov = coverage.Coverage(include=[filename], config_file=False, data_file=None, timid=True)
    cov.set_option("run:dynamic_context", "test_function")

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ShippingFeeTests)
    log = io.StringIO()
    with cov.collect():
        result = unittest.TextTestRunner(stream=log).run(suite)
    if not result.wasSuccessful():
        raise SystemExit(log.getvalue())

    print(f"unittest：{result.testsRun} 个测试全部通过")
    print("行号  运费代码               执行该行的测试")
    contexts = cov.get_data().contexts_by_lineno(filename)
    for lineno, labels in sorted(contexts.items()):
        source = linecache.getline(filename, lineno).strip()
        # 示例只有一个测试类，显示方法名即可。
        tests = sorted(label.rsplit(".", 1)[-1] for label in labels)
        print(f"{lineno:>4}  {source:<21}  {', '.join(tests)}")


if __name__ == "__main__":
    main()
