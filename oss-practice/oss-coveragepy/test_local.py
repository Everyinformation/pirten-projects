"""本地 Coverage.py 公开 API 测试。运行 python3 -B -m unittest -v test_local。"""

import inspect
import io
import json
import runpy
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
# 示例模块也会把项目根目录加入 sys.path，导入完成后一起恢复。
with patch.object(sys, "path", [str(ROOT), *sys.path]):
    import coverage
    from coverage.exceptions import ConfigError, DataError, NoDataError, NoSource, NotPython
    from examples_local import ex04_real, ex05_compose, ex06_options

if Path(coverage.__file__).resolve() != ROOT / "coverage" / "__init__.py":
    raise ImportError("未加载当前项目的 coverage 包")


class CoverageTests(unittest.TestCase):
    def setUp(self) -> None:
        # 独立的四行模块让行号和覆盖率不受测试代码布局影响。
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        target = self.directory / "limits.py"
        target.write_text(
            "def clamp(x):\n"
            "    if x < 0:\n"
            "        x = 0\n"
            "    return x\n",
            encoding="utf-8",
        )
        self.filename = str(target)

    def make_coverage(
        self, *, branch: bool = False, data_file: Path | None = None
    ) -> coverage.Coverage:
        return coverage.Coverage(
            config_file=False,
            data_file=data_file,
            include=[self.filename],
            branch=branch,
            timid=True,
        )

    def test_start_stop_and_executed_lines(self) -> None:
        cov = self.make_coverage()
        previous = coverage.Coverage.current()
        cov.start()
        try:
            self.assertIs(coverage.Coverage.current(), cov)
            clamp = runpy.run_path(self.filename)["clamp"]
            self.assertEqual(clamp(3), 3)
        finally:
            cov.stop()
        self.assertIs(coverage.Coverage.current(), previous)
        clamp(-1)  # 停止后执行的第 3 行不应被记录。
        data = cov.get_data()
        self.assertEqual(data.measured_files(), {self.filename})
        self.assertCountEqual(data.lines(self.filename), [1, 2, 4])
        self.assertFalse(data.has_arcs())

    def test_analysis_reports_missing_statement(self) -> None:
        cov = self.make_coverage()
        with cov.collect():
            runpy.run_path(self.filename)["clamp"](3)
        self.assertEqual(
            cov.analysis2(self.filename), (self.filename, [1, 2, 3, 4], [], [3], "3")
        )
        self.assertEqual(cov.analysis(self.filename), (self.filename, [1, 2, 3, 4], [3], "3"))

    def test_exclusion_changes_analysis(self) -> None:
        cov = self.make_coverage()
        cov.exclude(r"x = 0")
        with cov.collect():
            runpy.run_path(self.filename)["clamp"](3)
        _, statements, excluded, missing, _ = cov.analysis2(self.filename)
        self.assertEqual(statements, [1, 2, 4])
        self.assertEqual(excluded, [3])
        self.assertEqual(missing, [])

    def test_branch_coverage_accumulates(self) -> None:
        cov = self.make_coverage()
        cov.set_option("run:branch", True)
        self.assertTrue(cov.get_option("run:branch"))
        with cov.collect():
            clamp = runpy.run_path(self.filename)["clamp"]
            self.assertEqual(clamp(-1), 0)
        self.assertEqual(cov.analysis2(self.filename)[3], [])
        self.assertEqual(cov.branch_stats(self.filename), {2: (2, 1)})
        with cov.collect():
            clamp(3)
        self.assertEqual(cov.branch_stats(self.filename), {2: (2, 2)})
        self.assertIn((2, 4), cov.get_data().arcs(self.filename))

    def test_text_report(self) -> None:
        cov = self.make_coverage()
        with cov.collect():
            runpy.run_path(self.filename)["clamp"](3)
        output = io.StringIO()
        percent = cov.report(file=output, show_missing=True)
        self.assertEqual(percent, 75.0)
        self.assertIn("Missing", output.getvalue())
        self.assertRegex(output.getvalue(), r"limits\.py\s+4\s+1\s+75%\s+3\b")

    def test_json_report_identifies_missing_branch(self) -> None:
        cov = self.make_coverage(branch=True)
        with cov.collect():
            runpy.run_path(self.filename)["clamp"](-1)
        output = self.directory / "report.json"
        percent = cov.json_report(outfile=str(output))
        report = json.loads(output.read_text(encoding="utf-8"))
        self.assertAlmostEqual(percent, 100 * 5 / 6)
        self.assertTrue(report["meta"]["branch_coverage"])
        (file_report,) = report["files"].values()
        self.assertEqual(file_report["missing_lines"], [])
        self.assertEqual(file_report["missing_branches"], [[2, 4]])

    def test_save_load_and_erase(self) -> None:
        data_file = self.directory / ".coverage"
        cov = self.make_coverage(data_file=data_file)
        with cov.collect():
            runpy.run_path(self.filename)["clamp"](3)
        cov.save()
        self.assertTrue(data_file.is_file())
        restored = self.make_coverage(data_file=data_file)
        restored.load()
        self.assertCountEqual(restored.get_data().lines(self.filename), [1, 2, 4])
        restored.erase()
        self.assertFalse(data_file.exists())

    def test_query_by_context(self) -> None:
        cov = self.make_coverage()
        with cov.collect():
            clamp = runpy.run_path(self.filename)["clamp"]
            cov.switch_context("negative")
            clamp(-1)
            cov.switch_context("positive")
            clamp(3)
        data = cov.get_data()
        self.assertEqual(data.contexts_by_lineno(self.filename)[3], ["negative"])
        data.set_query_context("positive")
        self.assertCountEqual(data.lines(self.filename), [2, 4])
        data.set_query_contexts(None)
        self.assertCountEqual(data.lines(self.filename), [1, 2, 3, 4])

    def test_report_without_measurements(self) -> None:
        cov = self.make_coverage()
        with self.assertRaises(NoDataError):
            cov.report(file=io.StringIO())

    def test_empty_source_has_no_missing_statements(self) -> None:
        Path(self.filename).write_text("", encoding="utf-8")
        cov = self.make_coverage()
        self.assertEqual(cov.analysis2(self.filename), (self.filename, [], [], [], ""))
        self.assertEqual(cov.report(morfs=[self.filename], file=io.StringIO()), 100.0)

    def test_unexecuted_source_has_zero_coverage(self) -> None:
        cov = self.make_coverage()
        self.assertEqual(cov.analysis2(self.filename)[3], [1, 2, 3, 4])
        self.assertEqual(cov.report(morfs=[self.filename], file=io.StringIO()), 0.0)

    def test_collect_stops_when_measured_code_raises(self) -> None:
        cov = self.make_coverage()
        previous = coverage.Coverage.current()
        with self.assertRaises(TypeError):
            with cov.collect():
                runpy.run_path(self.filename)["clamp"](None)
        self.assertIs(coverage.Coverage.current(), previous)
        self.assertCountEqual(cov.get_data().lines(self.filename), [1, 2])

    def test_unknown_option_rejected_on_read_and_write(self) -> None:
        cov = self.make_coverage()
        with self.assertRaisesRegex(ConfigError, "run:unknown_option"):
            cov.get_option("run:unknown_option")
        with self.assertRaisesRegex(ConfigError, "run:unknown_option"):
            cov.set_option("run:unknown_option", True)

    def test_switch_context_before_start(self) -> None:
        cov = self.make_coverage()
        with self.assertRaisesRegex(coverage.CoverageException, "not started"):
            cov.switch_context("too_early")

    def test_analysis_rejects_missing_source(self) -> None:
        cov = self.make_coverage()
        missing = self.directory / "missing.py"
        with self.assertRaisesRegex(NoSource, r"missing\.py"):
            cov.analysis2(str(missing))

    def test_analysis_rejects_invalid_python(self) -> None:
        cov = self.make_coverage()
        Path(self.filename).write_text("if :\n    pass\n", encoding="utf-8")
        with self.assertRaisesRegex(NotPython, r"limits\.py"):
            cov.analysis2(self.filename)

    def test_invalid_report_format_does_not_affect_next_report(self) -> None:
        cov = self.make_coverage()
        with cov.collect():
            runpy.run_path(self.filename)["clamp"](3)
        output = io.StringIO()
        with self.assertRaisesRegex(ConfigError, "invalid_format"):
            cov.report(file=output, output_format="invalid_format")
        self.assertEqual(output.getvalue(), "")
        self.assertEqual(cov.report(file=output), 75.0)
        self.assertIn("limits.py", output.getvalue())


class CoverageDataTests(unittest.TestCase):
    def new_data(self) -> coverage.CoverageData:
        data = coverage.CoverageData(no_disk=True)
        self.addCleanup(data.close, force=True)
        return data

    def test_add_lines_merges_records(self) -> None:
        data = self.new_data()
        data.add_lines({"a.py": [1, 2]})
        data.add_lines({"a.py": [2, 3]})
        self.assertCountEqual(data.lines("a.py"), [1, 2, 3])

    def test_arcs_round_trip(self) -> None:
        data = self.new_data()
        arcs = [(-1, 1), (1, 3), (3, -1)]
        data.add_arcs({"a.py": arcs})
        restored = self.new_data()
        restored.loads(data.dumps())
        self.assertTrue(restored.has_arcs())
        self.assertCountEqual(restored.arcs("a.py"), arcs)
        self.assertCountEqual(restored.lines("a.py"), [1, 3])

    def test_unmeasured_file_and_empty_line_list(self) -> None:
        data = self.new_data()
        filename = "示例/计算 [1].py"
        data.add_lines({})
        self.assertEqual(data.measured_files(), set())
        self.assertIsNone(data.lines(filename))
        data.add_lines({filename: []})
        self.assertEqual(data.measured_files(), {filename})
        self.assertEqual(data.lines(filename), [])

    def test_none_context_restores_unlabelled_recording(self) -> None:
        data = self.new_data()
        data.set_context("test")
        data.add_lines({"a.py": [1]})
        self.assertEqual(data.set_context(None), "test")
        data.add_lines({"a.py": [2]})
        self.assertEqual(data.measured_contexts(), {"test", ""})
        data.set_query_context("")
        self.assertEqual(data.lines("a.py"), [2])
        data.set_query_context("unknown")
        self.assertEqual(data.lines("a.py"), [])
        data.set_query_contexts(None)
        self.assertCountEqual(data.lines("a.py"), [1, 2])

    def test_sparse_line_numbers_and_duplicates(self) -> None:
        data = self.new_data()
        # 7 和 8 跨越行号位图的字节边界，远处的行号检查稀疏记录。
        data.add_lines({"a.py": [1_000_000, 8, 7, 1, 8, 1_000_000]})
        self.assertCountEqual(data.lines("a.py"), [1, 7, 8, 1_000_000])

    def test_mixed_line_and_arc_data_preserves_original_records(self) -> None:
        lines = self.new_data()
        lines.add_lines({"a.py": [2, 4]})
        with self.assertRaises(DataError):
            lines.add_arcs({"a.py": [(2, 3)]})
        self.assertFalse(lines.has_arcs())
        self.assertCountEqual(lines.lines("a.py"), [2, 4])

        arcs = self.new_data()
        arcs.add_arcs({"a.py": [(2, 3)]})
        with self.assertRaises(DataError):
            arcs.add_lines({"a.py": [4]})
        self.assertTrue(arcs.has_arcs())
        self.assertEqual(arcs.arcs("a.py"), [(2, 3)])

    def test_invalid_context_regex_preserves_previous_filter(self) -> None:
        data = self.new_data()
        data.set_context("first")
        data.add_lines({"a.py": [1]})
        data.set_context("second")
        data.add_lines({"a.py": [2]})
        data.set_query_context("first")
        with self.assertRaises(ConfigError):
            data.set_query_contexts(["second", "["])
        self.assertEqual(data.lines("a.py"), [1])

    def test_loads_rejects_unrecognized_bytes(self) -> None:
        data = self.new_data()
        with self.assertRaises(DataError):
            data.loads(b"invalid coverage data")
        self.assertEqual(data.measured_files(), set())

    def test_read_only_missing_database_is_not_created(self) -> None:
        directory = self.enterContext(tempfile.TemporaryDirectory())
        path = Path(directory) / "missing.coverage"
        data = coverage.CoverageData(basename=path, read_only=True)
        self.addCleanup(data.close, force=True)
        with self.assertRaises(DataError):
            data.read()
        self.assertFalse(path.exists())


class ShippingExampleTests(unittest.TestCase):
    def setUp(self) -> None:
        source, start = inspect.getsourcelines(ex04_real.shipping_fee)
        self.lineno = {text.strip(): n for n, text in enumerate(source, start)}

    def test_ex05_maps_statements_to_test_methods(self) -> None:
        with redirect_stdout(io.StringIO()) as output:
            ex05_compose.main()
        summary, _, *rows = output.getvalue().splitlines()
        self.assertIn("3 个测试全部通过", summary)
        expected = {
            "if express:": "test_express, test_free, test_standard",
            "return 1500": "test_express",
            "if subtotal >= 9900:": "test_free, test_standard",
            "return 0": "test_free",
            "return 600": "test_standard",
        }
        self.assertEqual(
            [" ".join(row.split()) for row in rows],
            [f"{self.lineno[code]} {code} {tests}" for code, tests in expected.items()],
        )

    def test_ex06_reports_separate_groups_then_all_tests(self) -> None:
        with redirect_stdout(io.StringIO()) as output:
            ex06_options.main()
        standard, rest = output.getvalue().split("加急配送：")
        express, combined = rest.split("全部测试：")
        express_line = self.lineno["return 1500"]
        standard_lines = [
            self.lineno[code] for code in ("if subtotal >= 9900:", "return 0", "return 600")
        ]
        self.assertIn(f"普通配送：覆盖率 77.8%，未覆盖行 [{express_line}]", standard)
        self.assertIn("test_free, test_standard", standard)
        self.assertNotIn("test_express", standard)
        self.assertIn(f"覆盖率 33.3%，未覆盖行 {standard_lines}", express)
        self.assertIn(f"第 {express_line} 行：test_express", express)
        self.assertNotIn("test_free", express)
        self.assertNotIn("test_standard", express)
        self.assertIn("覆盖率 100.0%，未覆盖行 []", combined)
        self.assertIn("test_express, test_free, test_standard", combined)

    def collect_shipping_tests(self) -> coverage.Coverage:
        cov = coverage.Coverage(
            include=[ex04_real.__file__],
            branch=True,
            config_file=False,
            data_file=None,
            timid=True,
        )
        cov.set_option("run:dynamic_context", "test_function")
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(ex05_compose.ShippingFeeTests)
        with cov.collect():
            result = suite.run(unittest.TestResult())
        self.assertTrue(result.wasSuccessful(), result.failures + result.errors)
        return cov

    def test_ex06_single_context_uses_configured_precision(self) -> None:
        cov = self.collect_shipping_tests()
        cov.set_option("report:precision", 2)
        with redirect_stdout(io.StringIO()) as output:
            ex06_options.show_report(cov, "免运费", [r"\.test_free$"])
        summary, *rows = output.getvalue().splitlines()
        self.assertIn("免运费：覆盖率 55.56%", summary)
        self.assertEqual(
            [row.strip() for row in rows],
            [
                f"第 {self.lineno[code]} 行：test_free"
                for code in ("if express:", "if subtotal >= 9900:", "return 0")
            ],
        )

    def test_ex06_unmatched_pattern_keeps_collected_data(self) -> None:
        cov = self.collect_shipping_tests()
        data = cov.get_data()
        before = data.contexts_by_lineno(ex04_real.__file__)
        with redirect_stdout(io.StringIO()) as output:
            ex06_options.show_report(cov, "无匹配", [r"\.test_unknown$"])
        self.assertEqual(output.getvalue().strip(), f"无匹配：覆盖率 0%，未覆盖行 {sorted(before)}")
        after = data.contexts_by_lineno(ex04_real.__file__)
        self.assertEqual(after.keys(), before.keys())
        for line, labels in before.items():
            self.assertCountEqual(after[line], labels)

    def test_failed_shipping_tests_stop_both_examples(self) -> None:
        for example in (ex05_compose, ex06_options):
            with self.subTest(example=example.__name__):
                with patch.object(ex04_real, "shipping_fee", return_value=0):
                    with self.assertRaisesRegex(SystemExit, "test_express"):
                        example.main()


if __name__ == "__main__":
    unittest.main()
