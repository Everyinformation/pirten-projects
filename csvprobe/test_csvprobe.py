import csv
import json
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from csvprobe import profile_csv


class CsvProbeTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "sample.csv"

    def run_cli(self, *args, stdin=None):
        path = "-" if stdin is not None else self.path
        result = subprocess.run(
            [sys.executable, Path(__file__).with_name("csvprobe.py"), path, *args],
            input=stdin,
            capture_output=True,
        )
        result.stdout = result.stdout.decode("utf-8")
        result.stderr = result.stderr.decode("utf-8")
        return result

    def run_json(self, *args, parse_float=float, stdin=None):
        result = self.run_cli("--json", *args, stdin=stdin)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout, parse_float=parse_float)

    def assert_cli_error(self, result, *messages):
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("Traceback", result.stderr)
        for message in messages:
            self.assertIn(message, result.stderr)

    def profile_literals(self, values):
        # 每个字面量单独占一列，避免其他文本让整列退回 string 而掩盖误判。
        with self.path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow([f"v{i}" for i in range(len(values))])
            writer.writerow(values)
        return self.run_json("--delimiter", ",", parse_float=Decimal)["columns"]

    def test_non_decimal_and_non_finite_literals_are_text(self):
        values = [
            "NaN", "-NaN", "sNaN", "nan", "inf", "-Inf", "Infinity", "+INFINITY",
            "1_000", "1.2_3", "1e1_0", "0xFF", "-0X10", "0x1.fp3", "0b11", "0o77",
            ".", "+.", "1e", "1e-", "1.2.3", "１２３",
        ]
        for value, column in zip(values, self.profile_literals(values), strict=True):
            with self.subTest(value=value):
                self.assertEqual(column["type"], "string")
                self.assertEqual(column["stats"], {})
                self.assertEqual(column["top"], [{"value": value, "count": 1}])

    def test_numeric_looking_text_prevents_partial_statistics(self):
        data = b"a,b,c,d\n1,2.5,3,4\nNaN,-Infinity,5_000,0xff\n"
        report = self.run_json(stdin=data)
        for column in report["columns"]:
            self.assertEqual(column["type"], "string")
            self.assertEqual(column["non_empty"], 2)
            self.assertEqual(column["stats"], {})
            self.assertEqual(len(column["top"]), 2)

    def test_float_overflow_and_underflow_keep_original_text(self):
        values = ["1e309", "-1E309", "1e-9999", "-1.2e-400"]
        for value, column in zip(values, self.profile_literals(values), strict=True):
            with self.subTest(value=value):
                self.assertEqual(column["type"], "string")
                self.assertEqual(column["top"], [{"value": value, "count": 1}])

    def test_exponents_beyond_decimal_limits_do_not_crash(self):
        values = ["1e9999999999999999999999", "1e-9999999999999999999999"]
        columns = self.profile_literals(values)
        self.assertEqual([col["type"] for col in columns], ["string", "string"])

    def test_valid_scientific_and_decimal_values_keep_precision(self):
        values = ["+.5", "-2.", "1E+308", "-1e-300", "5e-324", "0e-9999", "9007199254740993.5"]
        for value, column in zip(values, self.profile_literals(values), strict=True):
            with self.subTest(value=value):
                self.assertEqual(column["type"], "float")
                self.assertEqual(column["stats"]["min"], Decimal(value))
                self.assertEqual(column["stats"]["mean"], Decimal(value))

    def test_only_valid_fixed_width_calendar_dates_are_dates(self):
        valid = ["0001-01-01", "2000-02-29", "2024-02-29", "9999-12-31"]
        invalid = [
            "0000-01-01", "1900-02-29", "2100-02-29", "2024-04-31", "2024-13-01",
            "2024-00-01", "2024-01-00", "2024-2-29", "2024/02/29", "2024-W09-4",
            "2024-02-29T12:00:00", "２０２４-０２-２９",
        ]
        values = valid + invalid + ["20240229"]
        expected = ["date"] * len(valid) + ["string"] * len(invalid) + ["integer"]
        for value, kind, col in zip(values, expected, self.profile_literals(values), strict=True):
            with self.subTest(value=value):
                self.assertEqual(col["type"], kind)

    def test_only_complete_true_and_false_literals_are_boolean(self):
        valid = [" true ", "FALSE", "TrUe", "fAlSe"]
        invalid = ["yes", "no", "on", "off", "T", "F", "true1", "notfalse", "false!", "ＴＲＵＥ"]
        values = valid + invalid + ["0", "1"]
        expected = ["boolean"] * len(valid) + ["string"] * len(invalid) + ["integer", "integer"]
        for value, kind, col in zip(values, expected, self.profile_literals(values), strict=True):
            with self.subTest(value=value):
                self.assertEqual(col["type"], kind)

    def test_sample_uses_only_first_records_for_all_statistics(self):
        self.path.write_text(
            "n,label\n1,A\n3,B\n1,A\n9,C,extra\nbad,B\n9,C,extra\n", encoding="utf-8"
        )
        sample = self.run_json("--sample", "3", "--top", "1")
        self.assertEqual((sample["rows"], sample["duplicate_rows"]), (3, 1))
        n, label = sample["columns"]
        self.assertEqual((n["type"], n["unique"], n["non_empty"]), ("integer", 2, 3))
        self.assertEqual(n["stats"], {"min": 1, "max": 3, "mean": 5 / 3, "median": 1})
        self.assertEqual(label["top"], [{"value": "A", "count": 2}])
        full = self.run_json()
        self.assertEqual((full["rows"], full["duplicate_rows"]), (6, 2))
        self.assertEqual(len(full["columns"]), 3)
        self.assertEqual(full["columns"][0]["type"], "string")

    def test_sample_counts_csv_records_with_blanks_and_multiline_fields(self):
        data = '\nitem;n\n\n"two\nlines";1\n;\n\nignored;99\n'
        report = self.run_json("--sample", "2", stdin=data.encode())
        self.assertEqual(report["rows"], 2)
        item, n = report["columns"]
        self.assertEqual(item["top"], [{"value": "two\nlines", "count": 1}])
        self.assertEqual((n["empty"], n["stats"]["max"]), (1, 1))

    def test_sample_sniffs_delimiter_after_multiline_first_field(self):
        data = b'n\n"one\ntwo";3\nbad;\xff\n'
        report = self.run_json("--sample", "1", stdin=data)
        first, second = report["columns"]
        self.assertEqual(first["top"], [{"value": "one\ntwo", "count": 1}])
        self.assertEqual(second["stats"]["mean"], 3)

    def test_sample_stops_before_malformed_record(self):
        data = b'a,b\n1,2\n"unclosed,3\n'
        for args in ((), ("--delimiter", ",")):
            with self.subTest(args=args):
                result = self.run_cli("--sample", "1", *args, stdin=data)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("行数: 1", result.stdout)
                self.assertIn("b\t1\t0\t1\tinteger\tmin=2", result.stdout)
        self.assert_cli_error(self.run_cli(stdin=data), "CSV")

    def test_sample_ignores_decoding_error_only_after_limit(self):
        data = b"a,b\n1,2\n3,\xff\n"
        self.assertEqual(self.run_json("--sample", "1", stdin=data)["rows"], 1)
        self.assert_cli_error(self.run_cli("--sample", "2", stdin=data), "--encoding")

    def test_sample_larger_than_input_matches_full_profile(self):
        for data in (b"", b"a,b\n", b"a,b\n1,2\n3,4\n"):
            with self.subTest(data=data):
                self.assertEqual(self.run_json("--sample", "10", stdin=data), self.run_json(stdin=data))

    def test_sample_rejects_invalid_limits(self):
        for limit in ("0", "-1", "1.5"):
            with self.subTest(limit=limit):
                self.assert_cli_error(self.run_cli("--sample", limit, stdin=b"a\n1\n"), "--sample")

    def test_example_csv_sample_and_full_profile(self):
        path = Path(__file__).with_name("example.csv")
        first = profile_csv(path, sample=3)
        full = profile_csv(path)
        self.assertEqual((first.rows, first.duplicate_rows), (3, 0))
        self.assertEqual((full.rows, full.duplicate_rows), (6, 1))
        self.assertEqual((first.columns[2].stats["mean"], full.columns[2].stats["mean"]), (8, 10))
        self.assertEqual((first.columns[-1].type, full.columns[-1].type), ("empty", "string"))

    def test_stdin_sniffs_delimiter_and_replays_sample_once(self):
        data = "品名;数量\r\n" + "甲;2\r\n" * 2000 + "乙;4\r\n"
        report = self.run_json(stdin=data.encode("utf-8-sig"))
        self.assertEqual(report["rows"], 2001)
        self.assertEqual(report["duplicate_rows"], 1999)
        name, quantity = report["columns"]
        self.assertEqual(name["name"], "品名")
        self.assertEqual(name["top"], [
            {"value": "甲", "count": 2000}, {"value": "乙", "count": 1}
        ])
        self.assertEqual(quantity["stats"]["max"], 4)

    def test_empty_stdin(self):
        self.assertEqual(self.run_json(stdin=b""), {"rows": 0, "duplicate_rows": 0, "columns": []})

    def test_json_unique_and_nonconsecutive_repeats(self):
        self.path.write_text(
            "code,tag,note\n01,A,\n1,A,\n01,B,\n 01 , A ,  \n01,A,\n1,a,\n",
            encoding="utf-8",
        )
        report = self.run_json("--top", "1")
        self.assertEqual(report["rows"], 6)
        self.assertEqual(report["duplicate_rows"], 2)
        code, tag, note = report["columns"]
        self.assertEqual([code["unique"], tag["unique"], note["unique"]], [2, 3, 0])
        self.assertEqual(tag["top"], [{"value": "A", "count": 4}])
        self.assertEqual(note["empty"], 6)

    def test_duplicate_rows_keep_field_boundaries_and_extra_fields(self):
        data = (
            'a,b\n"x,y",z\nx,"y,z"\n"x,y",z\n'
            '1\n1,\n1,,x\n1,,y\n1,,x\n'
        )
        report = self.run_json("--delimiter", ",", stdin=data.encode())
        self.assertEqual(report["rows"], 8)
        self.assertEqual(report["duplicate_rows"], 2)
        self.assertEqual([col["unique"] for col in report["columns"]], [3, 2, 2])
        self.assertEqual(report["columns"][2]["empty"], 5)

    def test_duplicate_and_empty_names_do_not_shadow_existing_names(self):
        data = "id, id ,id_2,,column_4,  ,id\n1,a,3,4,5,6,7\n2,b,3,4,5,6,7\n"
        self.path.write_text(data, encoding="utf-8")
        expected = ["id", "id_3", "id_2", "column_4_2", "column_4", "column_6", "id_4"]
        columns = self.run_json()["columns"]
        self.assertEqual([col["name"] for col in columns], expected)
        self.assertEqual(columns[0]["stats"]["mean"], 1.5)
        self.assertEqual(columns[1]["top"][0], {"value": "a", "count": 1})
        self.assertEqual(columns[2]["stats"]["mean"], 3)
        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([line.split("\t")[0] for line in result.stdout.splitlines()[3:]], expected)

    def test_empty_header_fields_and_leading_blank_lines(self):
        report = self.run_json(stdin=b'\r\n\r\n,,""\r\n1,2,3\r\n')
        self.assertEqual(report["rows"], 1)
        self.assertEqual([col["name"] for col in report["columns"]],
                         ["column_1", "column_2", "column_3"])
        self.assertEqual([col["stats"]["mean"] for col in report["columns"]], [1, 2, 3])

    def test_short_and_long_records_include_late_columns(self):
        data = b"column_3,b\n1\n2,3\n4,5,6\n7,,8,9\n10\n"
        report = self.run_json(stdin=data)
        self.assertEqual(report["rows"], 5)
        columns = report["columns"]
        self.assertEqual([col["name"] for col in columns],
                         ["column_3", "b", "column_3_2", "column_4"])
        self.assertEqual([col["non_empty"] for col in columns], [5, 2, 2, 1])
        self.assertEqual([col["empty"] for col in columns], [0, 3, 3, 4])
        self.assertEqual([col["stats"]["mean"] for col in columns], [4.8, 4, 7, 9])

    def test_uneven_records_keep_header_delimiter(self):
        for sep in (";", "\t", "|"):
            with self.subTest(delimiter=sep):
                data = f"a{sep}b\n1\n2{sep}3{sep}4\n{sep}{sep}\n"
                report = self.run_json(stdin=data.encode())
                self.assertEqual(report["rows"], 3)
                self.assertEqual([col["name"] for col in report["columns"]],
                                 ["a", "b", "column_3"])
                self.assertEqual([col["empty"] for col in report["columns"]], [1, 2, 2])

    def test_single_header_uses_unquoted_delimiter_in_later_rows(self):
        for sep in (";", "\t", "|"):
            with self.subTest(delimiter=sep):
                data = f'item\n"one,two"\n2{sep}3\n4{sep}5{sep}6\n'
                self.path.write_text(data, encoding="utf-8")
                profile = profile_csv(self.path)
                self.assertEqual(profile.rows, 3)
                first, second, third = profile.columns
                self.assertEqual(first.stats["top"][0], ("one,two", 1))
                self.assertEqual((second.name, second.non_empty), ("column_2", 2))
                self.assertEqual((third.name, third.empty), ("column_3", 2))

    def test_only_delimiters_count_as_records_including_extra_empty_fields(self):
        report = self.run_json(stdin=b"a,b\n,\n,,\n\n,,\n,\n")
        self.assertEqual((report["rows"], report["duplicate_rows"]), (4, 2))
        self.assertEqual(len(report["columns"]), 3)
        for column in report["columns"]:
            self.assertEqual(column["type"], "empty")
            self.assertEqual(column["empty"], 4)
            self.assertEqual(column["non_empty"], 0)
            self.assertEqual(column["unique"], 0)

    def test_empty_and_multiline_records_can_repeat(self):
        data = 'name,n\n"two\nlines",1\n,\n\n"two\nlines",1\n,\n'
        report = self.run_json(stdin=data.encode())
        self.assertEqual(report["rows"], 4)
        self.assertEqual(report["duplicate_rows"], 2)
        self.assertEqual([col["unique"] for col in report["columns"]], [1, 1])

    def test_text_duplicate_rows_and_unique_counts(self):
        result = self.run_cli(stdin=b"n,tag\n1,A\n1,A\n4,B\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [
            "行数: 3",
            "重复行数: 1",
            "列名\t非空\t空值\t唯一值数\t类型\t统计",
            "n\t3\t0\t2\tinteger\tmin=1 max=4 mean=2 median=1",
            'tag\t3\t0\t2\tstring\ttop={"A": 2, "B": 1}',
        ])

    def test_manual_delimiter_skips_sniffing_and_keeps_quoted_fields(self):
        self.path.write_text('name^n\n"a^b"^3\n', encoding="utf-8")
        with patch("csv.Sniffer.sniff") as sniff:
            rows, columns, _ = profile_csv(self.path, delimiter="^")
            sniff.assert_not_called()
        self.assertEqual(rows, 1)
        self.assertEqual(columns[0][4]["top"], [("a^b", 1)])
        self.assertEqual(columns[1][4]["mean"], 3)

    def test_gbk_file_and_stdin_with_manual_delimiter(self):
        data = "产品:数量\n苹果:2\n梨:4\n".encode("gbk")
        self.path.write_bytes(data)
        args = ("--encoding", "gbk", "--delimiter", ":", "--top", "1")
        file_report = self.run_json(*args)
        self.assertEqual(self.run_json(*args, stdin=data), file_report)
        name, quantity = file_report["columns"]
        self.assertEqual(name["name"], "产品")
        self.assertEqual(name["top"], [{"value": "苹果", "count": 1}])
        self.assertEqual(quantity["stats"]["mean"], 3)

    def test_tab_delimiter_in_text_mode(self):
        result = self.run_cli("--delimiter", r"\t", stdin=b"a\tb\n1\t2\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("b\t1\t0\t1\tinteger\tmin=2", result.stdout)

    def test_invalid_delimiters(self):
        for value in ("", "||", "\n"):
            with self.subTest(delimiter=value):
                result = self.run_cli("--delimiter", value, stdin=b"a,b\n")
                self.assert_cli_error(result, "--delimiter", "分隔符")

    def test_missing_file_and_directory(self):
        self.assert_cli_error(self.run_cli("--json"), "sample.csv", "不存在")
        self.path.mkdir()
        self.assert_cli_error(self.run_cli(), "sample.csv", "目录")

    def test_unknown_encoding(self):
        self.path.touch()
        result = self.run_cli("--encoding", "missing-codec")
        self.assert_cli_error(result, "编码", "missing-codec")

    def test_decode_errors_do_not_print_partial_reports(self):
        data = b"n\n" + b"1\n" * 5000 + b"\xff\n"
        self.path.write_bytes(data)
        for stdin, label in ((None, "sample.csv"), (data, "标准输入")):
            with self.subTest(source=label):
                result = self.run_cli("--json", "--encoding", "utf-8", stdin=stdin)
                self.assert_cli_error(result, label, "utf-8", "--encoding")

    def test_malformed_csv_error(self):
        result = self.run_cli("--json", stdin=b'a,b\n"unclosed,1\n')
        self.assert_cli_error(result, "标准输入", "CSV")

    def test_json_numeric_columns(self):
        self.path.write_text(
            "数量,价格\n-2,0.1\n3,0.2\n8,\n,1.5\n,2.2\n", encoding="utf-8"
        )
        self.assertEqual(self.run_json(), {
            "rows": 5,
            "duplicate_rows": 0,
            "columns": [
                {
                    "name": "数量", "type": "integer", "non_empty": 3, "empty": 2,
                    "unique": 3,
                    "stats": {"min": -2, "max": 8, "mean": 3, "median": 3},
                    "top": [],
                },
                {
                    "name": "价格", "type": "float", "non_empty": 4, "empty": 1,
                    "unique": 4,
                    "stats": {"min": 0.1, "max": 2.2, "mean": 1, "median": 0.85},
                    "top": [],
                },
            ],
        })

    def test_json_preserves_decimal_precision(self):
        self.path.write_text("n\n9007199254740993\n9007199254740994\n", encoding="utf-8")
        stats = self.run_json(parse_float=Decimal)["columns"][0]["stats"]
        self.assertEqual(stats, {
            "min": 9007199254740993, "max": 9007199254740994,
            "mean": Decimal("9007199254740993.5"), "median": Decimal("9007199254740993.5"),
        })

    def test_json_string_top_order_escaping_and_limit(self):
        self.path.write_text(
            '标签\n"甲""乙"\n"丙\n丁"\n"丙\n丁"\n01\n其他\n""\n', encoding="utf-8"
        )
        top = [
            {"value": "丙\n丁", "count": 2},
            {"value": '甲"乙', "count": 1},
            {"value": "01", "count": 1},
        ]
        self.assertEqual(self.run_json()["columns"], [{
            "name": "标签", "type": "string", "non_empty": 5, "empty": 1,
            "unique": 4, "stats": {}, "top": top,
        }])
        self.assertEqual(self.run_json("--top", "1")["columns"][0]["top"], top[:1])

    def test_json_boolean_date_and_empty_columns(self):
        self.path.write_text("flag,day,note\ntrue,2024-02-29,\n", encoding="utf-8")
        columns = self.run_json()["columns"]
        self.assertEqual([col["type"] for col in columns], ["boolean", "date", "empty"])
        for column in columns:
            self.assertEqual(column["stats"], {})
            self.assertEqual(column["top"], [])
        self.assertEqual(columns[2]["non_empty"], 0)
        self.assertEqual(columns[2]["empty"], 1)

    def test_json_empty_file(self):
        self.path.touch()
        self.assertEqual(self.run_json(), {"rows": 0, "duplicate_rows": 0, "columns": []})

    def test_cli_counts_quoted_and_blank_fields(self):
        self.path.write_text('品名,数量\n"甲,乙",0\n,2\n丙,  \n', encoding="utf-8")
        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout.splitlines(),
            [
                "行数: 3",
                "重复行数: 0",
                "列名\t非空\t空值\t唯一值数\t类型\t统计",
                '品名\t2\t1\t2\tstring\ttop={"甲,乙": 1, "丙": 1}',
                "数量\t2\t1\t2\tinteger\tmin=0 max=2 mean=1 median=1",
            ],
        )

    def test_detects_semicolon_tab_and_pipe(self):
        for delimiter in (";", "\t", "|"):
            with self.subTest(delimiter=delimiter):
                self.path.write_text(
                    f"a{delimiter}b\n1{delimiter}\n{delimiter}2\n", encoding="utf-8"
                )
                rows, columns, _ = profile_csv(self.path)
                self.assertEqual(rows, 2)
                self.assertEqual([col[:4] for col in columns],
                                 [("a", 1, 1, "integer"), ("b", 1, 1, "integer")])

    def test_falls_back_to_comma_when_sniffing_fails(self):
        self.path.write_text("a,b\n1,2\n\n3\n", encoding="utf-8")
        with patch("csv.Sniffer.sniff", side_effect=csv.Error):
            rows, columns, _ = profile_csv(self.path)
        self.assertEqual(rows, 2)
        self.assertEqual([col[:4] for col in columns],
                         [("a", 2, 0, "integer"), ("b", 1, 1, "integer")])
        self.assertEqual(columns[1][4], {"min": 2, "max": 2, "mean": 2, "median": 2})

    def test_all_six_types_ignoring_blank_fields(self):
        self.path.write_text(
            "数量,价格,启用,日期,品名,备注\n"
            "-2,+.5, TrUe ,2024-02-29,甲,  \n"
            "+7,1e-2,FALSE, 2025-01-01 ,乙,\n"
            ",,,,,\n",
            encoding="utf-8",
        )
        rows, columns, _ = profile_csv(self.path)
        self.assertEqual(rows, 3)
        self.assertEqual([col[:4] for col in columns], [
            ("数量", 2, 1, "integer"),
            ("价格", 2, 1, "float"),
            ("启用", 2, 1, "boolean"),
            ("日期", 2, 1, "date"),
            ("品名", 2, 1, "string"),
            ("备注", 0, 3, "empty"),
        ])
        for index in (2, 3, 5):
            self.assertEqual(columns[index][4], {})

    def test_mixed_types_only_promote_numbers(self):
        self.path.write_text(
            "number,flag,binary,mixed\n"
            "1,true,0,2024-01-01\n"
            "2.5,false,1,2024-01-02\n"
            "3,1,0,true\n",
            encoding="utf-8",
        )
        columns = profile_csv(self.path).columns
        self.assertEqual([col[:4] for col in columns], [
            ("number", 3, 0, "float"),
            ("flag", 3, 0, "string"),
            ("binary", 3, 0, "integer"),
            ("mixed", 3, 0, "string"),
        ])

    def test_one_text_value_beyond_sniff_sample_makes_column_string(self):
        self.path.write_text("n\n" + "1\n" * 4200 + "unknown\n", encoding="utf-8")
        stats = {"top": [("1", 4200), ("unknown", 1)]}
        self.assertEqual(profile_csv(self.path), (4201, [("n", 4201, 0, "string", stats, 2)], 4199))

    def test_invalid_calendar_date_is_string(self):
        self.path.write_text("day\n2023-02-29\n", encoding="utf-8")
        stats = {"top": [("2023-02-29", 1)]}
        self.assertEqual(profile_csv(self.path), (1, [("day", 1, 0, "string", stats, 1)], 0))

    def test_header_only(self):
        self.path.write_text("a,b\n", encoding="utf-8")
        self.assertEqual(
            profile_csv(self.path),
            (0, [("a", 0, 0, "empty", {}, 0), ("b", 0, 0, "empty", {}, 0)], 0),
        )

    def test_empty_file(self):
        self.path.touch()
        self.assertEqual(profile_csv(self.path), (0, [], 0))

    def test_numeric_stats_keep_duplicates_and_skip_blanks(self):
        self.path.write_text(
            "n,amount\n9,2e1\n-3,-1.5\n2, \n2,0\n,0.1\n,0.2\n", encoding="utf-8"
        )
        columns = profile_csv(self.path).columns
        self.assertEqual(columns[0][4], {"min": -3, "max": 9, "mean": 2.5, "median": 2})
        self.assertEqual(columns[1][4], {
            "min": -1.5, "max": 20, "mean": Decimal("3.76"), "median": Decimal("0.1")
        })

    def test_even_median_averages_middle_values(self):
        self.path.write_text("price\n0.2\n-1\n2\n0.1\n", encoding="utf-8")
        columns = profile_csv(self.path).columns
        self.assertEqual(columns[0][4]["median"], Decimal("0.15"))

    def test_mean_preserves_small_value_between_large_opposites(self):
        self.path.write_text("n\n1e30\n0.6\n-1e30\n", encoding="utf-8")
        columns = profile_csv(self.path).columns
        self.assertEqual(columns[0][4]["mean"], Decimal("0.2"))

    def test_top_three_ignore_blanks_and_break_ties_by_first_seen(self):
        self.path.write_text(
            'tag\nB\nA\nC\nD\nC\nD\nC\n B \n""\n  \n', encoding="utf-8"
        )
        columns = profile_csv(self.path).columns
        self.assertEqual(columns[0][4], {"top": [("C", 3), ("B", 2), ("D", 2)]})

    def test_cli_top_limit_preserves_numeric_text_in_mixed_column(self):
        self.path.write_text("code\n01\n1\n01\ntext\n1\n01\n", encoding="utf-8")
        result = self.run_cli("--top", "2")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines()[-1],
                         'code\t6\t0\t3\tstring\ttop={"01": 3, "1": 2}')

    def test_cli_rejects_nonpositive_top(self):
        self.path.touch()
        for value in ("0", "-1"):
            with self.subTest(value=value):
                result = self.run_cli("--top", value)
                self.assertEqual(result.returncode, 2)
                self.assertIn("--top 必须为正整数", result.stderr)


if __name__ == "__main__":
    unittest.main()
