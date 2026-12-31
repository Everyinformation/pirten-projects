import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from loglens import (
    count_by_level,
    filter_levels,
    filter_time_range,
    iter_parse_lines,
    parse_line,
    parse_lines,
    top_messages,
    main,
)


class ParseLineTests(unittest.TestCase):
    def test_space_separated_timestamp(self):
        record = parse_line("2026-12-31 22:00:01 INFO message")

        self.assertEqual(
            record,
            {
                "time": datetime(2026, 12, 31, 22, 0, 1),
                "level": "INFO",
                "message": "message",
            },
        )

    def test_iso_t_timestamp(self):
        record = parse_line("2026-12-31T22:00:01 ERROR message")

        self.assertEqual(record["time"], datetime(2026, 12, 31, 22, 0, 1))
        self.assertEqual(record["level"], "ERROR")
        self.assertEqual(record["message"], "message")

    def test_unparsable_line_is_preserved_as_raw(self):
        line = "this is not a structured log line"

        self.assertEqual(parse_line(line), {"raw": line})

    def test_parse_lines_keeps_input_order(self):
        lines = [
            "2026-12-31 22:00:01 INFO started",
            "unstructured line",
        ]

        self.assertEqual(parse_lines(lines)[0]["message"], "started")
        self.assertEqual(parse_lines(lines)[1], {"raw": "unstructured line"})


class MalformedInputAuditTests(unittest.TestCase):
    def _run_stats_file(self, contents: bytes) -> str:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "audit.log"
            path.write_bytes(contents)
            output = StringIO()
            with redirect_stdout(output):
                status = main(["stats", str(path)])
        self.assertEqual(status, 0)
        return output.getvalue()

    def test_empty_file(self):
        self.assertEqual(self._run_stats_file(b""), "Total: 0\n")

    def test_file_with_only_blank_lines(self):
        self.assertEqual(self._run_stats_file(b"\n\r\n\n"), "Total: 3\n")

    def test_crlf_line_endings(self):
        contents = (
            b"2026-12-31 22:00:01 INFO first\r\n"
            b"2026-12-31T22:00:02 ERROR second\r\n"
        )

        self.assertEqual(
            self._run_stats_file(contents), "Total: 2\nINFO: 1\nERROR: 1\n"
        )

    def test_final_line_without_newline(self):
        contents = (
            "2026-12-31 22:00:01 INFO first\n"
            "2026-12-31 22:00:02 ERROR final"
        ).encode("utf-8")

        self.assertEqual(
            self._run_stats_file(contents), "Total: 2\nINFO: 1\nERROR: 1\n"
        )

    def test_very_long_message(self):
        message = "x" * 200_000

        record = parse_line(f"2026-12-31 22:00:01 INFO {message}")

        self.assertEqual(record["message"], message)

    def test_unicode_and_chinese_message(self):
        message = "用户 123 登录失败 😀"

        record = parse_line(f"2026-12-31T22:00:01 ERROR {message}")

        self.assertEqual(record["message"], message)
        self.assertEqual(top_messages([record]), [("用户 # 登录失败 😀", 1)])

    def test_incomplete_timestamps_remain_raw(self):
        incomplete_lines = [
            "2026-12-31 22:00 INFO missing seconds",
            "2026-12-31T22:00 ERROR missing seconds",
            "2026-12-31 INFO missing time",
        ]

        for line in incomplete_lines:
            with self.subTest(line=line):
                self.assertEqual(parse_line(line), {"raw": line})


class StreamingAuditTests(unittest.TestCase):
    def test_iter_parse_lines_is_lazy(self):
        class TrackingLines:
            def __init__(self):
                self.consumed = 0

            def __iter__(self):
                for line in (
                    "2026-12-31 22:00:01 INFO first",
                    "2026-12-31 22:00:02 INFO second",
                ):
                    self.consumed += 1
                    yield line

        source = TrackingLines()
        records = iter_parse_lines(source)

        self.assertEqual(source.consumed, 0)
        self.assertEqual(next(records)["message"], "first")
        self.assertEqual(source.consumed, 1)
        self.assertEqual(next(records)["message"], "second")
        self.assertEqual(source.consumed, 2)

    def test_cli_uses_lazy_parser_instead_of_batch_parse_lines(self):
        output = StringIO()
        with patch("sys.stdin", StringIO("2026-12-31 22:00:01 INFO first\n")):
            with patch(
                "loglens.parse_lines",
                side_effect=AssertionError("CLI must use iter_parse_lines"),
            ):
                with redirect_stdout(output):
                    status = main(["stats", "-"])

        self.assertEqual(status, 0)
        self.assertEqual(output.getvalue(), "Total: 1\nINFO: 1\n")


class LevelAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.records = parse_lines(
            [
                "2026-12-31 22:00:01 info started",
                "2026-12-31 22:00:02 WARNING disk space is low",
                "2026-12-31 22:00:03 error request failed",
                "2026-12-31 22:00:04 NOTICE maintenance message",
                "not a log record",
            ]
        )

    def test_count_by_level_normalizes_case_and_skips_raw(self):
        self.assertEqual(
            count_by_level(self.records),
            {"INFO": 1, "WARNING": 1, "ERROR": 1, "NOTICE": 1},
        )

    def test_filter_levels_keeps_warning_and_more_severe(self):
        filtered = filter_levels(self.records, "warning")

        self.assertEqual(
            [record["level"] for record in filtered], ["WARNING", "error"]
        )

    def test_filter_levels_excludes_unknown_levels_and_raw_records(self):
        filtered = filter_levels(self.records, "INFO")

        self.assertEqual(
            [record["level"] for record in filtered], ["info", "WARNING", "error"]
        )

    def test_filter_levels_rejects_unknown_minimum_level(self):
        with self.assertRaisesRegex(ValueError, "unknown minimum log level"):
            filter_levels(self.records, "notice")


class TimeRangeTests(unittest.TestCase):
    def setUp(self):
        self.records = parse_lines(
            [
                "2026-12-31 22:00:01 INFO first",
                "2026-12-31 22:00:02 INFO second",
                "2026-12-31T22:00:03 ERROR third",
                "2026-12-31 22:00:04 INFO fourth",
                "not a log record",
            ]
        )

    def test_filter_time_range_includes_equal_boundaries(self):
        filtered = filter_time_range(
            self.records,
            start=datetime(2026, 12, 31, 22, 0, 2),
            end="2026-12-31T22:00:03",
        )

        self.assertEqual(
            [record["message"] for record in filtered], ["second", "third"]
        )

    def test_filter_time_range_supports_open_ended_bounds(self):
        filtered = filter_time_range(self.records, end="2026-12-31 22:00:02")

        self.assertEqual(
            [record["message"] for record in filtered], ["first", "second"]
        )

    def test_filter_time_range_can_return_empty_result(self):
        filtered = filter_time_range(
            self.records,
            start="2027-01-01T00:00:00",
            end="2027-01-01T00:00:01",
        )

        self.assertEqual(filtered, [])

    def test_filter_time_range_rejects_invalid_time_text_and_type(self):
        with self.assertRaisesRegex(ValueError, "invalid start time"):
            filter_time_range(self.records, start="not a timestamp")
        with self.assertRaisesRegex(ValueError, "invalid end time"):
            filter_time_range(self.records, end=42)

    def test_filter_time_range_rejects_reversed_bounds(self):
        with self.assertRaisesRegex(ValueError, "earlier than or equal"):
            filter_time_range(
                self.records,
                start="2026-12-31T22:00:03",
                end="2026-12-31T22:00:02",
            )

    def test_filter_time_range_rejects_mixed_timezone_boundaries(self):
        with self.assertRaisesRegex(ValueError, "compatible timezone awareness"):
            filter_time_range(
                self.records,
                start=datetime(2026, 12, 31, 22, 0, 1, tzinfo=timezone.utc),
                end=datetime(2026, 12, 31, 22, 0, 2),
            )


class TopMessagesTests(unittest.TestCase):
    def setUp(self):
        self.records = parse_lines(
            [
                "2026-12-31 22:00:01 ERROR user 123 failed",
                "2026-12-31 22:00:02 ERROR user 456 failed",
                "2026-12-31 22:00:03 INFO cache 1 miss",
                "2026-12-31 22:00:04 INFO cache 2 miss",
                "2026-12-31 22:00:05 ERROR user 789 failed",
                "2026-12-31 22:00:06 INFO startup complete",
                "unstructured line",
            ]
        )

    def test_top_messages_normalizes_numbers_and_orders_by_frequency(self):
        self.assertEqual(
            top_messages(self.records, n=2),
            [("user # failed", 3), ("cache # miss", 2)],
        )

    def test_top_messages_supports_top_n_and_skips_raw_records(self):
        self.assertEqual(top_messages(self.records, n=1), [("user # failed", 3)])

    def test_top_messages_zero_returns_empty_and_negative_is_invalid(self):
        self.assertEqual(top_messages(self.records, n=0), [])
        with self.assertRaisesRegex(ValueError, "non-negative integer"):
            top_messages(self.records, n=-1)


class CliTests(unittest.TestCase):
    def _assert_cli_error(self, arguments, message):
        error_output = StringIO()
        with redirect_stderr(error_output):
            with self.assertRaises(SystemExit) as raised:
                main(arguments)

        self.assertNotEqual(raised.exception.code, 0)
        self.assertIn(message, error_output.getvalue())
        self.assertNotIn("Traceback", error_output.getvalue())

    def test_stats_reads_a_temporary_file_and_prints_total_and_levels(self):
        contents = "\n".join(
            [
                "2026-12-31 22:00:01 INFO started",
                "2026-12-31 22:00:02 error failed",
                "not a log record",
            ]
        )
        with TemporaryDirectory() as directory:
            path = Path(directory) / "application.log"
            path.write_text(contents, encoding="utf-8")
            output = StringIO()
            with redirect_stdout(output):
                status = main(["stats", str(path)])

        self.assertEqual(status, 0)
        self.assertEqual(output.getvalue(), "Total: 3\nINFO: 1\nERROR: 1\n")

    def test_stats_reads_stdin_when_path_is_dash(self):
        output = StringIO()
        with patch(
            "sys.stdin", StringIO("2026-12-31T22:00:01 WARNING low\n")
        ):
            with redirect_stdout(output):
                status = main(["stats", "-"])

        self.assertEqual(status, 0)
        self.assertEqual(output.getvalue(), "Total: 1\nWARNING: 1\n")

    def test_stats_json_contains_level_total_and_top_message_fields(self):
        contents = "\n".join(
            [
                "2026-12-31 22:00:01 INFO user 123 failed",
                "2026-12-31 22:00:02 ERROR user 456 failed",
                "2026-12-31 22:00:03 WARNING disk is low",
                "unstructured line",
            ]
        )
        with TemporaryDirectory() as directory:
            path = Path(directory) / "application.log"
            path.write_text(contents, encoding="utf-8")
            output = StringIO()
            with redirect_stdout(output):
                status = main(
                    [
                        "stats",
                        str(path),
                        "--json",
                        "--level",
                        "warning",
                        "--top",
                        "1",
                    ]
                )

        self.assertEqual(status, 0)
        result = json.loads(output.getvalue())
        self.assertEqual(result["total"], 2)
        self.assertEqual(result["levels"], {"ERROR": 1, "WARNING": 1})
        self.assertEqual(
            result["top_messages"], [{"message": "user # failed", "count": 1}]
        )

    def test_stats_top_option_is_available_in_human_output(self):
        output = StringIO()
        with patch("sys.stdin", StringIO("2026-12-31 22:00:01 INFO user 42 failed\n")):
            with redirect_stdout(output):
                status = main(["stats", "-", "--top", "1"])

        self.assertEqual(status, 0)
        self.assertEqual(
            output.getvalue(),
            "Total: 1\nINFO: 1\nTop messages:\nuser # failed: 1\n",
        )

    def test_stats_grep_and_exclude_can_be_combined(self):
        output = StringIO()
        input_text = "\n".join(
            [
                "2026-12-31 22:00:01 INFO user 1 failed",
                "2026-12-31 22:00:02 INFO user 2 failed",
                "2026-12-31 22:00:03 INFO health check failed",
                "2026-12-31 22:00:04 INFO user 3 passed",
            ]
        )
        with patch("sys.stdin", StringIO(input_text)):
            with redirect_stdout(output):
                status = main(
                    [
                        "stats",
                        "-",
                        "--grep",
                        "failed",
                        "--exclude",
                        "health",
                        "--json",
                        "--top",
                        "1",
                    ]
                )

        self.assertEqual(status, 0)
        result = json.loads(output.getvalue())
        self.assertEqual(result["total"], 2)
        self.assertEqual(result["levels"], {"INFO": 2})
        self.assertEqual(
            result["top_messages"], [{"message": "user # failed", "count": 2}]
        )

    def test_stats_invalid_grep_regex_exits_with_code_two_without_traceback(self):
        error_output = StringIO()
        with patch("sys.stdin", StringIO("2026-12-31 22:00:01 INFO message\n")):
            with redirect_stderr(error_output):
                with self.assertRaises(SystemExit) as raised:
                    main(["stats", "-", "--grep", "["])

        self.assertEqual(raised.exception.code, 2)
        self.assertIn("invalid --grep regular expression", error_output.getvalue())
        self.assertNotIn("Traceback", error_output.getvalue())

    def test_stats_invalid_exclude_regex_exits_with_code_two(self):
        error_output = StringIO()
        with patch("sys.stdin", StringIO("2026-12-31 22:00:01 INFO message\n")):
            with redirect_stderr(error_output):
                with self.assertRaises(SystemExit) as raised:
                    main(["stats", "-", "--exclude", "["])

        self.assertEqual(raised.exception.code, 2)
        self.assertIn("invalid --exclude regular expression", error_output.getvalue())

    def test_stats_missing_file_has_clear_nonzero_error(self):
        with TemporaryDirectory() as directory:
            missing_path = Path(directory) / "does-not-exist.log"

            self._assert_cli_error(
                ["stats", str(missing_path)], "cannot read"
            )

    def test_stats_directory_path_has_clear_nonzero_error(self):
        with TemporaryDirectory() as directory:
            self._assert_cli_error(["stats", directory], "cannot read")

    def test_stats_top_negative_and_zero_are_rejected(self):
        for value in ("-1", "0"):
            with self.subTest(value=value):
                error_output = StringIO()
                with redirect_stderr(error_output):
                    with self.assertRaises(SystemExit) as raised:
                        main(["stats", "-", "--top", value])

                self.assertEqual(raised.exception.code, 2)
                self.assertIn("must be a positive integer", error_output.getvalue())
                self.assertNotIn("Traceback", error_output.getvalue())

    def test_stats_invalid_level_has_clear_nonzero_error(self):
        self._assert_cli_error(
            ["stats", "-", "--level", "NOTICE"], "unknown minimum log level"
        )


if __name__ == "__main__":
    unittest.main()
