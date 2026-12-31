import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from envlens import audit_env, diff_env, mask_value, parse_env


class ParseEnvTests(unittest.TestCase):
    def test_empty_and_comment_lines(self):
        for text in ("", "\n  \n", "# comment\n  # X=ignored\n", "\ufeff", "\ufeff# note\r\n"):
            with self.subTest(text=text):
                result = parse_env(text)
                self.assertEqual(result, {})
                self.assertEqual(result.duplicates, [])

    def test_bom_is_removed_only_at_start_of_input(self):
        result = parse_env("\ufeffexport A=first\r\nA=second\r\nB=\ufeffdata")
        self.assertEqual(result, {"A": "second", "B": "\ufeffdata"})
        self.assertEqual(result.duplicates, ["A"])

    def test_crlf_and_key_whitespace_preserve_equals_in_values(self):
        result = parse_env("\tA \t= x=y==  # note\r\n  B\t = ' x=y ' \r\n C = \"==\"\r\n")
        self.assertEqual(result, {"A": "x=y==", "B": " x=y ", "C": "=="})

    def test_export_and_whitespace(self):
        result = parse_env("  export MODE = test \r\nexport\tLEVEL=2\r\nexported=yes")
        self.assertEqual(result, {"MODE": "test", "LEVEL": "2", "exported": "yes"})

    def test_quoted_values_preserve_spaces_and_hashes(self):
        result = parse_env(
            "A = '  one # two  ' # ignored\n"
            'B="three # four"# ignored\n'
            "C='\"quoted\"'\n"
        )
        self.assertEqual(result, {"A": "  one # two  ", "B": "three # four", "C": '"quoted"'})

    def test_unquoted_comment_requires_whitespace(self):
        result = parse_env("A=one#two # ignored\nB=#literal\nC=more words\t# ignored")
        self.assertEqual(result, {"A": "one#two", "B": "#literal", "C": "more words"})

    def test_escaped_quotes_do_not_end_the_value_or_start_a_comment(self):
        result = parse_env(
            r'A="left\" # right" # ignored' + "\n" + r"B='it\'s # fine' # ignored"
        )
        self.assertEqual(result, {"A": 'left" # right', "B": "it's # fine"})

    def test_double_quote_escapes_and_even_backslashes_before_closing_quote(self):
        result = parse_env(r'A="雪\nb\tc\r\q\\" # note')
        self.assertEqual(result["A"], "雪\nb\tc\r\\q\\")

    def test_single_quotes_and_bare_paths_preserve_literal_escapes(self):
        result = parse_env(r"A='a\nb\tc\\d'" + "\n" + r"B=C:\new\test")
        self.assertEqual(result, {"A": r"a\nb\tc\d", "B": r"C:\new\test"})

    def test_escaped_dollar_is_literal_and_other_references_still_expand(self):
        result = parse_env(
            "A=ok\n"
            r'B="\$A \${A} $A \\$A"' "\n"
            r"C=\$A $A \# text # comment"
        )
        self.assertEqual(result["B"], r"$A ${A} ok \ok")
        self.assertEqual(result["C"], "$A ok # text")

    def test_unclosed_quotes_after_crlf_report_physical_line_number(self):
        for line in ('A="open', "A='open", r'A="open\"', r"A='open\'"):
            with self.subTest(line=line):
                with self.assertRaisesRegex(ValueError, r"line 3: unclosed quote"):
                    parse_env("\ufeff# header\r\n\r\n" + line)

    def test_only_first_equals_sign_splits_assignment(self):
        self.assertEqual(parse_env("EXPR=x=y=z"), {"EXPR": "x=y=z"})

    def test_empty_values(self):
        for raw in ("", "   ", "''", '""', " # comment"):
            with self.subTest(raw=raw):
                self.assertEqual(parse_env("EMPTY=" + raw), {"EMPTY": ""})

    def test_missing_equals_reports_original_line_number(self):
        with self.assertRaisesRegex(ValueError, r"line 4: missing '='"):
            parse_env("# heading\n\nA=ok\nexport BROKEN\n")

    def test_duplicates_preserve_first_key_order_and_last_value(self):
        result = parse_env("B=1\nA=2\nexport B=3\nA=4\nB=5")
        self.assertIsInstance(result, dict)
        self.assertEqual(list(result.items()), [("B", "5"), ("A", "4")])
        self.assertEqual(result.duplicates, ["B", "A", "B"])
        self.assertEqual(parse_env("B=1").duplicates, [])

    def test_invalid_key_or_quotes_report_line_number(self):
        for invalid in ("=value", "A='open", 'B="closed" extra'):
            with self.subTest(invalid=invalid):
                with self.assertRaisesRegex(ValueError, r"line 2:"):
                    parse_env("X=ok\n" + invalid)

    def test_long_plain_and_quoted_lines_keep_the_full_value(self):
        literal = "z" * (1024 * 1024)
        result = parse_env(f'NAME=demo\nA={literal} # note\nB="{literal}\\n$NAME"')
        self.assertEqual(result["A"], literal)
        self.assertEqual(result["B"], literal + "\ndemo")
        with self.assertRaisesRegex(ValueError, "line 2: unclosed quote"):
            parse_env('A=ok\nB="' + literal)

    def test_unicode_separators_cannot_turn_value_fragments_into_keys(self):
        for separator in ("\x85", "\u2028", "\u2029"):
            with self.subTest(separator=separator):
                value = "prefix" + separator + "fragment=other"
                self.assertEqual(
                    parse_env("ITEM=" + value + "\rNEXT=ok"),
                    {"ITEM": value, "NEXT": "ok"},
                )

    def test_ten_thousand_keys_with_references(self):
        rows = ["ITEM_0=base"] + [f"ITEM_{i}=$ITEM_0/{i}" for i in range(1, 10_000)]
        result = parse_env("\n".join(rows))
        self.assertEqual(len(result), 10_000)
        self.assertEqual(result["ITEM_9999"], "base/9999")
        self.assertEqual(result.duplicates, [])
        self.assertEqual(audit_env(result), [])


class VariableExpansionTests(unittest.TestCase):
    def test_self_and_mutual_references_are_never_rescanned(self):
        result = parse_env("SELF=$SELF\nA=${B}\nB=$A\nC=$EXT", environ={"EXT": "$C"})
        self.assertEqual(result, {"SELF": "$SELF", "A": "${B}", "B": "${B}", "C": "$C"})

    @patch("envlens._MAX_EXPANSION_GROWTH", 12)
    def test_expansion_limit_counts_growth_across_lines_and_resets_per_parse(self):
        # Each $A adds six characters beyond the two-character reference.
        text = "A=abcdefgh\nB=$A$A"
        with self.assertRaisesRegex(ValueError, "line 3: variable expansion limit"):
            parse_env(text + "\nC=$B")
        self.assertEqual(parse_env(text)["B"], "abcdefghabcdefgh")

    def test_expand_previous_keys_in_unquoted_and_double_quoted_values(self):
        result = parse_env(
            "export ROOT=/app\n"
            "DIR_2=$ROOT/data # ignored\n"
            'LABEL="${DIR_2}set # $ROOT" # ignored'
        )
        self.assertEqual(result["DIR_2"], "/app/data")
        self.assertEqual(result["LABEL"], "/app/dataset # /app")

    def test_single_quotes_keep_both_forms_literal(self):
        result = parse_env("A=one\nB= '$A ${EXT}' # ignored", environ={"EXT": "two"})
        self.assertEqual(result["B"], "$A ${EXT}")

    def test_environ_is_a_fallback_and_is_not_modified(self):
        environ = {"BASE": "outside", "EMPTY": "fallback", "EXT": "ext"}
        result = parse_env(
            "BASE=$BASE/local\nEMPTY=\nOUT=${BASE}-${EXT}-$EMPTY", environ=environ
        )
        self.assertEqual(
            result, {"BASE": "outside/local", "EMPTY": "", "OUT": "outside/local-ext-"}
        )
        self.assertEqual(environ, {"BASE": "outside", "EMPTY": "fallback", "EXT": "ext"})

    def test_undefined_and_forward_references_keep_original_spelling(self):
        result = parse_env("A=$MISSING:${LATER}\nLATER=ok\nB=$A")
        self.assertEqual(result["A"], "$MISSING:${LATER}")
        self.assertEqual(result["B"], "$MISSING:${LATER}")

    def test_process_environment_is_ignored_by_default(self):
        with patch.dict("os.environ", {"ENVLENS_TEST_ONLY": "process-value"}):
            result = parse_env("A=$ENVLENS_TEST_ONLY")
        self.assertEqual(result["A"], "$ENVLENS_TEST_ONLY")

    def test_reassignment_expands_using_the_previous_value(self):
        result = parse_env("A=one\nA=${A}/two\nB=$A")
        self.assertEqual(result, {"A": "one/two", "B": "one/two"})
        self.assertEqual(result.duplicates, ["A"])


class DiffEnvTests(unittest.TestCase):
    def test_returns_only_sorted_keys_in_each_category(self):
        a = parse_env("Z=old\nW=same\nR=gone\nB=apple\nA=first\nC=kept")
        b = parse_env("Y=new\nZ=updated\nW=same\nB=aside\nD=extra\nC=kept")
        self.assertEqual(
            diff_env(a, b),
            {
                "added": ["D", "Y"],
                "removed": ["A", "R"],
                "changed": ["B", "Z"],
                "unchanged": ["C", "W"],
            },
        )

    def test_missing_keys_are_distinct_from_empty_values(self):
        a = {"OLD": "", "BOTH": "", "EDIT": ""}
        b = {"NEW": "", "BOTH": "", "EDIT": "filled"}
        self.assertEqual(
            diff_env(a, b),
            {
                "added": ["NEW"],
                "removed": ["OLD"],
                "changed": ["EDIT"],
                "unchanged": ["BOTH"],
            },
        )

    def test_empty_inputs_return_all_four_lists(self):
        self.assertEqual(
            diff_env({}, {}),
            {"added": [], "removed": [], "changed": [], "unchanged": []},
        )


class MaskValueTests(unittest.TestCase):
    def test_empty_value_stays_empty(self):
        self.assertEqual(mask_value(""), "")

    def test_short_values_are_fully_hidden(self):
        for value in ("a", "ab", "abc", "abcd"):
            with self.subTest(length=len(value)):
                self.assertEqual(mask_value(value), "***")

    def test_long_values_show_only_first_and_last_characters(self):
        self.assertEqual(mask_value("abcde"), "a***e")
        self.assertEqual(mask_value("abcdefghij"), "a***j")
        self.assertEqual(mask_value("春夏秋冬雪"), "春***雪")

    def test_unsafe_or_padded_endpoints_are_fully_hidden(self):
        for value in ("a    ", "    b", "\nabcde", "abcde\r", "\tname", "text\u202e"):
            with self.subTest(value=value):
                self.assertEqual(mask_value(value), "***")


class AuditEnvTests(unittest.TestCase):
    def test_empty_and_whitespace_only_values(self):
        env = parse_env("EMPTY=\nBLANK='  '\nCOUNT=0")
        self.assertEqual(
            audit_env(env),
            [{"key": "EMPTY", "type": "empty"}, {"key": "BLANK", "type": "empty"}],
        )

    def test_placeholders_ignore_case_and_surrounding_whitespace(self):
        values = (
            "ChangeMe", " example ", "xxx", "TODO", "XXXX",
            "replace_me", "change-me", "placeholder", "dummy",
        )
        for value in values:
            with self.subTest(value=value):
                self.assertEqual(
                    audit_env({"FIELD": value}),
                    [{"key": "FIELD", "type": "placeholder"}],
                )

    def test_valid_keys_and_partial_matches_have_no_issues(self):
        env = {"APP_2": "todoist", "_MODE": "examples", "COUNT": "20"}
        self.assertEqual(audit_env(env), [])
        self.assertEqual(audit_env({}), [])

    def test_invalid_key_names(self):
        for key in ("lower", "Mixed", "BAD-KEY", "2ND", "BAD.KEY"):
            with self.subTest(key=key):
                self.assertEqual(
                    audit_env({key: "ordinary"}),
                    [{"key": key, "type": "invalid_key"}],
                )

    def test_audit_uses_final_value_and_reports_duplicate_only_once(self):
        env = parse_env("MODE=todo\nMODE=\nMODE=active")
        self.assertEqual(audit_env(env), [{"key": "MODE", "type": "duplicate"}])
        self.assertEqual(env.duplicates, ["MODE", "MODE"])

    def test_multiple_issues_on_one_key_contain_only_key_and_type(self):
        env = parse_env("bad-key=previous\nbad-key=ChangeMe")
        self.assertEqual(
            audit_env(env),
            [
                {"key": "bad-key", "type": "placeholder"},
                {"key": "bad-key", "type": "invalid_key"},
                {"key": "bad-key", "type": "duplicate"},
            ],
        )


class CliTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def run_cli(self, *args, stdin=None):
        script = Path(__file__).resolve().with_name("envlens.py")
        return subprocess.run(
            [sys.executable, script, *args],
            cwd=self.root,
            input=stdin,
            capture_output=True,
            text=not isinstance(stdin, bytes),
        )

    def assert_cli_error(self, result):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertFalse(result.stdout)
        self.assertTrue(result.stderr)
        self.assertNotIn("Traceback", str(result.stderr))

    def test_strict_check_returns_one_for_each_issue_type(self):
        for data in ("MODE=", "MODE=todo", "bad-key=on", "MODE=dev\nMODE=prod"):
            with self.subTest(data=data):
                result = self.run_cli("check", "--strict", "-", stdin=data)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertEqual(result.stderr, "")
                self.assertIn("issues: 1", result.stdout)

    def test_strict_check_clean_input_returns_zero(self):
        result = self.run_cli("--strict", "check", "-", "--json", stdin="MODE=dev")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["issues"], [])

    def test_strict_diff_treats_each_change_as_a_difference(self):
        (self.root / "a.env").write_text("MODE=dev", encoding="utf-8")
        for data, category in (
            ("MODE=dev\nEXTRA=yes", "added"),
            ("", "removed"),
            ("MODE=prod", "changed"),
        ):
            with self.subTest(category=category):
                (self.root / "b.env").write_text(data, encoding="utf-8")
                result = self.run_cli("diff", "--strict", "a.env", "b.env", "--json")
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertEqual(result.stderr, "")
                self.assertTrue(json.loads(result.stdout)[category])

    def test_strict_diff_ignores_unchanged_keys_and_formatting(self):
        (self.root / "a.env").write_text("MODE=dev", encoding="utf-8")
        (self.root / "b.env").write_text("export MODE = 'dev' # note", encoding="utf-8")
        result = self.run_cli("diff", "a.env", "b.env", "--strict")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "added:\nremoved:\nchanged:\n")

    def test_strict_changes_only_exit_status_for_both_report_formats(self):
        (self.root / "a.env").write_text("MODE=changeme", encoding="utf-8")
        (self.root / "b.env").write_text("MODE=dev", encoding="utf-8")
        for command in (("check", "a.env"), ("diff", "a.env", "b.env")):
            for output in ((), ("--json",)):
                with self.subTest(command=command, output=output):
                    default = self.run_cli(*command, *output)
                    strict = self.run_cli(*command, *output, "--strict")
                    self.assertEqual(default.returncode, 0, default.stderr)
                    self.assertEqual(strict.returncode, 1, strict.stderr)
                    self.assertEqual(strict.stdout, default.stdout)
                    self.assertEqual(strict.stderr, "")

    def test_strict_preserves_input_error_exit_code(self):
        self.assert_cli_error(self.run_cli("check", "-", "--strict", stdin="BROKEN"))
        self.assert_cli_error(self.run_cli("diff", "--strict", "missing.env", "b.env"))

    def test_directory_as_file_fails_for_check_and_diff(self):
        (self.root / "folder").mkdir()
        (self.root / "ok.env").write_text("MODE=demo", encoding="utf-8")
        for args in (("check", "folder"), ("diff", "ok.env", "folder", "--json")):
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assert_cli_error(result)
                self.assertIn("folder", result.stderr)

    def test_invalid_encoding_and_binary_files_fail_before_reporting(self):
        (self.root / "ok.env").write_text("MODE=demo", encoding="utf-8")
        for data, error in (
            (b"MODE=sample\xff", "invalid UTF-8"),
            (b"MODE=sample\x00data", "binary"),
            (b"# sample\x01\x02\nMODE=demo", "binary"),
        ):
            (self.root / "bad.env").write_bytes(data)
            for args in (("check", "bad.env"), ("diff", "ok.env", "bad.env", "--json")):
                with self.subTest(error=error, args=args):
                    result = self.run_cli(*args)
                    self.assert_cli_error(result)
                    self.assertIn("bad.env", result.stderr)
                    self.assertIn(error, result.stderr)
                    self.assertNotIn("sample", result.stderr)

    def test_invalid_encoding_and_binary_stdin_are_rejected(self):
        for data, error in (
            (b"MODE=sample\xff", b"invalid UTF-8"),
            (b"MODE=sample\x00", b"binary"),
        ):
            with self.subTest(error=error):
                result = self.run_cli("check", "-", "--json", stdin=data)
                self.assert_cli_error(result)
                self.assertIn(error, result.stderr)
                self.assertNotIn(b"sample", result.stderr)

    def test_diff_same_file_succeeds_with_empty_groups(self):
        (self.root / "same.env").write_bytes("MODE\t= 演示\r\n".encode("utf-8"))
        args = ("diff", "same.env", "same.env")
        result = self.run_cli(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.stdout, "added:\nremoved:\nchanged:\n")
        result = self.run_cli(*args, "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout), {"added": [], "removed": [], "changed": []})

    def test_required_arguments_are_checked_before_reading_files(self):
        for args, missing in (
            ((), "command"),
            (("check", "--json"), "FILE"),
            (("diff",), "A, B"),
            (("diff", "absent.env"), "B"),
        ):
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assert_cli_error(result)
                self.assertIn("required: " + missing, result.stderr)

    def test_check_counts_distinct_keys_and_masks_issue_values(self):
        (self.root / "sample.env").write_text(
            "MODE=first\nMODE=second\nMODE=active\nEMPTY=\nLABEL=ChangeMe\nbad-key=abc",
            encoding="utf-8",
        )
        result = self.run_cli("check", "sample.env")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(
            result.stdout.splitlines(),
            [
                "keys: 4",
                "duplicates: 1 (MODE)",
                "issues: 4",
                "  duplicate MODE=a***e",
                "  empty EMPTY=",
                "  placeholder LABEL=C***e",
                "  invalid_key bad-key=***",
            ],
        )

    def test_check_clean_file_prints_only_counts(self):
        (self.root / "clean.env").write_text("MODE=active", encoding="utf-8")
        result = self.run_cli("check", "clean.env")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "keys: 1\nduplicates: 0\nissues: 0\n")

    def test_check_json_masks_values_and_deduplicates_names(self):
        (self.root / "sample.env").write_text(
            "MODE=first\nMODE=second\nMODE=active\nLABEL=todo\nOK=ordinary\nEMPTY=",
            encoding="utf-8",
        )
        result = self.run_cli("check", "sample.env", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(
            json.loads(result.stdout),
            {
                "keys": 4,
                "duplicates": ["MODE"],
                "issues": [
                    {"key": "MODE", "type": "duplicate", "masked_value": "a***e"},
                    {"key": "LABEL", "type": "placeholder", "masked_value": "***"},
                    {"key": "EMPTY", "type": "empty", "masked_value": ""},
                ],
            },
        )

    def test_check_stdin_text_and_json(self):
        data = "bad-key=sample\n"
        result = self.run_cli("check", "-", stdin=data)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout,
            "keys: 1\nduplicates: 0\nissues: 1\n  invalid_key bad-key=s***e\n",
        )
        result = self.run_cli("check", "--json", "-", stdin=data)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            json.loads(result.stdout),
            {
                "keys": 1,
                "duplicates": [],
                "issues": [
                    {"key": "bad-key", "type": "invalid_key", "masked_value": "s***e"}
                ],
            },
        )

    def test_check_stdin_parse_error_keeps_json_output_empty(self):
        result = self.run_cli("check", "-", "--json", stdin="OK=yes\nbroken_line")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("line 2", result.stderr)
        self.assertNotIn("broken_line", result.stderr)

    def test_check_reports_do_not_expose_value_fragments_or_extra_lines(self):
        data = 'bad="\\ninterior\\r"\nITEM=demo\u2028fragment=other'
        result = self.run_cli("check", "-", stdin=data)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout, "keys: 2\nduplicates: 0\nissues: 1\n  invalid_key bad=***\n"
        )
        result = self.run_cli("check", "-", "--json", stdin=data)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            json.loads(result.stdout)["issues"],
            [{"type": "invalid_key", "key": "bad", "masked_value": "***"}],
        )

    def test_repeated_doubling_fails_without_printing_a_value(self):
        data = "A=sample\n" + "A=$A$A\n" * 24
        result = self.run_cli("check", "-", "--json", stdin=data)
        self.assert_cli_error(result)
        self.assertIn("variable expansion limit", result.stderr)
        self.assertNotIn("sample", result.stderr)

    def test_diff_prints_only_added_removed_and_changed_keys(self):
        (self.root / "a.env").write_text("OLD=one\nMODE=slow\nSAME=yes", encoding="utf-8")
        (self.root / "b.env").write_text("NEW=two\nMODE=fast\nSAME=yes", encoding="utf-8")
        result = self.run_cli("diff", "a.env", "b.env")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.stdout, "added: NEW\nremoved: OLD\nchanged: MODE\n")

    def test_diff_json_contains_only_changed_categories_and_key_names(self):
        (self.root / "a.env").write_text("OLD=one\nMODE=slow\nSAME=yes", encoding="utf-8")
        (self.root / "b.env").write_text("NEW=two\nMODE=fast\nSAME=yes", encoding="utf-8")
        result = self.run_cli("diff", "a.env", "b.env", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(
            json.loads(result.stdout),
            {"added": ["NEW"], "removed": ["OLD"], "changed": ["MODE"]},
        )

    def test_missing_file_and_parse_errors_go_to_stderr_for_both_commands(self):
        (self.root / "good.env").write_text("OK=yes", encoding="utf-8")
        (self.root / "bad.env").write_text("OK=yes\nbroken_line", encoding="utf-8")
        for command in (("check",), ("diff", "good.env")):
            for filename in ("missing.env", "bad.env"):
                with self.subTest(command=command, filename=filename):
                    result = self.run_cli(*command, filename)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, "")
                    self.assertIn(filename, result.stderr)
                    self.assertNotIn("broken_line", result.stderr)
                    if filename == "bad.env":
                        self.assertIn("line 2", result.stderr)
