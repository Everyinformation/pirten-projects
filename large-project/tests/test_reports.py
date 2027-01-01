from dataclasses import FrozenInstanceError
import json
import unittest

from treeledger.diff import Change, DiffReport
from treeledger.errors import ReportError
from treeledger.reports import available_reporters, json_report, quote_path, render, text_report


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.path = '目录/line\n"\t\x1b\x85\u2028\u2029'
        self.report = DiffReport(1, 3, (Change("added", self.path),))

    def test_text_has_one_line_per_path(self):
        line = text_report(self.report)
        self.assertEqual(len(line.splitlines()), 1)
        self.assertIn("目录", line)
        self.assertNotIn("\x1b", line)
        kind, path = line.split("\t")
        self.assertEqual(kind, "added")
        self.assertEqual(json.loads(path), self.path)
        self.assertEqual(text_report(DiffReport(1, 2, ())), "No changes.")

    def test_json_round_trip(self):
        data = json_report(self.report)
        self.assertEqual(len(data.splitlines()), 1)
        self.assertEqual(json.loads(data), {
            "old": 1, "new": 3, "changes": [{"kind": "added", "path": self.path}],
        })

    def test_quoted_path_escapes_control_and_directional_characters_losslessly(self):
        controls = "".join(map(chr, range(1, 32))) + "".join(map(chr, range(127, 160)))
        name = controls + "\u202e\u2066\u2069\\u202e\U000e007f"
        quoted = quote_path(name)
        self.assertTrue(quoted.isprintable())
        self.assertEqual(json.loads(quoted), name)

    def test_registry_is_local_and_changes_are_frozen(self):
        reporter = available_reporters({"summary": lambda r: str(len(r.changes))})
        self.assertEqual(render(reporter["summary"], self.report), "1")
        self.assertNotIn("summary", available_reporters())
        with self.assertRaises(FrozenInstanceError):
            self.report.changes[0].path = "new"

    def test_reject_reserved_or_invalid_plugins(self):
        for extra in ([], {"json": str}, {"text": str}, {"": str}, {"bad name": str}, {"x": 1}):
            with self.subTest(extra=extra), self.assertRaises(ReportError):
                available_reporters(extra)

    def test_reject_invalid_result_and_wrap_plugin_failure(self):
        with self.assertRaises(ReportError):
            render(lambda report: None, self.report)
        with self.assertRaises(ReportError) as ctx:
            render(lambda report: 1 / 0, self.report)
        self.assertIsInstance(ctx.exception.__cause__, ZeroDivisionError)

    def test_plugin_diagnostic_does_not_echo_file_data(self):
        def broken(report):
            raise ValueError(report.changes[0].path)

        with self.assertRaises(ReportError) as ctx:
            render(broken, self.report)
        self.assertNotIn(self.path, str(ctx.exception))
        self.assertIsInstance(ctx.exception.__cause__, ValueError)
