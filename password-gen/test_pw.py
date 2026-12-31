"""pw.py 的单元测试和命令行测试。保险箱测试只用临时目录和虚构数据。"""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import itertools
import math
import os
from pathlib import Path
import string
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import call, patch

from pw import (
    DemoVault, WORDLIST, calculate_entropy, evaluate_password, generate_passphrase,
    generate_password, main,
)


class PasswordTests(unittest.TestCase):
    def test_all_nonempty_character_combinations(self):
        groups = {
            "lower": string.ascii_lowercase,
            "upper": string.ascii_uppercase,
            "digits": string.digits,
            "symbols": string.punctuation,
        }
        for flags in itertools.product((False, True), repeat=4):
            if not any(flags):
                continue
            options = dict(zip(groups, flags))
            with self.subTest(**options):
                password = generate_password(24, **options)
                self.assertEqual(len(password), 24)
                allowed = "".join(chars for key, chars in groups.items() if options[key])
                self.assertLessEqual(set(password), set(allowed))
                for key, chars in groups.items():
                    if options[key]:
                        self.assertTrue(set(password).intersection(chars))

    def test_retries_when_a_group_is_missing(self):
        with patch("pw.secrets.choice", side_effect="aA11aA1!"):
            self.assertEqual(generate_password(4), "aA1!")

    def test_minimum_length_follows_enabled_groups(self):
        for minimum, options in [
            (1, dict(lower=False, upper=False, symbols=False)),
            (2, dict(digits=False, symbols=False)),
            (3, dict(upper=False)),
            (4, {}),
        ]:
            with self.subTest(minimum=minimum):
                self.assertEqual(len(generate_password(minimum, **options)), minimum)
                with self.assertRaises(ValueError):
                    generate_password(minimum - 1, **options)

    def test_invalid_length(self):
        for length in (-1, 0, 3):
            with self.subTest(length=length), self.assertRaises(ValueError):
                generate_password(length)

    def test_all_groups_disabled(self):
        with self.assertRaises(ValueError):
            generate_password(lower=False, upper=False, digits=False, symbols=False)


class PassphraseTests(unittest.TestCase):
    def test_wordlist(self):
        self.assertEqual(len(WORDLIST), 1024)
        self.assertEqual(len(set(WORDLIST)), len(WORDLIST))
        for word in WORDLIST:
            self.assertRegex(word, r"^[a-z]{4}\Z")

    def test_default_passphrase(self):
        phrase = generate_passphrase()
        words = phrase.split("-")
        self.assertEqual(len(words), 8)
        self.assertLessEqual(set(words), set(WORDLIST))
        self.assertEqual(calculate_entropy(phrase), 80)

    def test_independent_choices_allow_repetition(self):
        with patch("pw.secrets.choice", side_effect=["moon", "lake", "moon"]) as choose:
            self.assertEqual(generate_passphrase(3, " "), "moon lake moon")
            self.assertEqual(choose.call_args_list, [call(WORDLIST)] * 3)

    def test_separators_do_not_add_entropy(self):
        for separator in ("-", " ", "_", "++", "7", "", "·"):
            with self.subTest(separator=separator):
                phrase = generate_passphrase(6, separator)
                self.assertEqual(len(phrase), 24 + 5 * len(separator))
                self.assertEqual(calculate_entropy(phrase), 60)

    def test_word_count_and_repeated_patterns(self):
        self.assertEqual(calculate_entropy(generate_passphrase(1)), 10)
        self.assertEqual(evaluate_password("moon-lake-tree-bird").level, "弱")
        self.assertEqual(evaluate_password("moon-lake-tree-bird-fish-boat").level, "中等")
        result = evaluate_password("-".join(["moon", "lake"] * 4))
        self.assertEqual(result.level, "弱")
        self.assertIn("重复", result.reason)

    def test_invalid_settings(self):
        for count in (-1, 0):
            with self.subTest(count=count), self.assertRaises(ValueError):
                generate_passphrase(count)
        for separator in ("\n", "a", "x-"):
            with self.subTest(separator=separator), self.assertRaises(ValueError):
                generate_passphrase(separator=separator)


class StrengthTests(unittest.TestCase):
    def test_passphrase_rating_boundaries(self):
        words = "moon lake tree bird fish boat snow star".split()
        for count, level in [(4, "弱"), (5, "中等"), (7, "中等"), (8, "强")]:
            with self.subTest(count=count):
                result = evaluate_password("-".join(words[:count]))
                self.assertEqual(result.entropy_bits, 10 * count)
                self.assertEqual(result.level, level)

    def test_unrecognized_phrases_use_character_entropy(self):
        for sample in ("moon-zzzz", "moon-lake_tree", "moonlakez"):
            with self.subTest(sample=sample):
                pool_size = 26 if sample.isalpha() else 58
                self.assertAlmostEqual(calculate_entropy(sample), len(sample) * math.log2(pool_size))

    def test_entropy_by_character_pool(self):
        self.assertEqual(calculate_entropy(""), 0)
        for password, size in [
            ("123456", 10), ("abc", 26), ("Abc", 52), ("Ab9", 62),
            ("Ab9!", 94), (" 密码密 ", 3), ("a密密", 27),
        ]:
            with self.subTest(password=password):
                self.assertAlmostEqual(
                    calculate_entropy(password), len(password) * math.log2(size)
                )

    def test_common_passwords_and_variants(self):
        for password in ("123456", "qwerty", "PASSWORD", "Password123!", "P@ssw0rd2026!"):
            with self.subTest(password=password):
                result = evaluate_password(password)
                self.assertEqual(result.level, "弱")
                self.assertIn("常见弱密码", result.reason)

    def test_patterns_override_high_entropy_estimates(self):
        for password, reason in [
            ("A" * 24, "重复"), ("aB3!" * 5, "重复"),
            (string.ascii_lowercase[::-1], "序列"), ("qwertyuiopasdfghjkl", "序列"),
            ("A" * 14 + "1!", "重复"), ("abc123" * 3 + "!", "重复"),
            ("abcdefghijklmno123!", "序列"),
        ]:
            with self.subTest(password=password):
                result = evaluate_password(password)
                self.assertGreater(result.entropy_bits, 80)
                self.assertEqual(result.level, "弱")
                self.assertIn(reason, result.reason)

    def test_extra_punctuation_on_repeated_pattern(self):
        self.assertEqual(evaluate_password("abc123abc123!").level, "弱")

    def test_strength_levels(self):
        for password, level in [
            ("", "弱"), ("   ", "弱"), ("s7!Q", "弱"),
            ("s7!Qp5#xR2", "中等"), ("s7!Qp5#xR2%vN9&bW4@z", "强"),
        ]:
            with self.subTest(password=password):
                self.assertEqual(evaluate_password(password).level, level)


class VaultTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "test.vault"
        self.master = "临时演示主密码"

    def test_store_update_and_reopen(self):
        vault = DemoVault(self.path, self.master, create=True)
        vault.set("测试邮箱", "仅供演示的旧值")
        vault.set("second-entry", "  spaces and quotes \"🗝\"  ")
        reopened = DemoVault(self.path, self.master)
        self.assertEqual(reopened.get("测试邮箱"), "仅供演示的旧值")
        reopened.set("测试邮箱", "更新后的演示值")
        final = DemoVault(self.path, self.master)
        self.assertEqual(final.names(), ["second-entry", "测试邮箱"])
        self.assertEqual(final.get("测试邮箱"), "更新后的演示值")
        self.assertEqual(final.get("second-entry"), "  spaces and quotes \"🗝\"  ")
        with self.assertRaisesRegex(ValueError, "没有该条目"):
            final.get("不存在")
        blob = self.path.read_bytes()
        for text in (self.master, *final.names(), *map(final.get, final.names())):
            self.assertNotIn(text.encode(), blob)
        if os.name == "posix":
            self.assertEqual(self.path.stat().st_mode & 0o077, 0)

    def test_same_entry_is_encrypted_differently_on_each_write(self):
        vault = DemoVault(self.path, self.master, create=True)
        vault.set("demo", "same value")
        first = self.path.read_bytes()
        vault.set("demo", "same value")
        self.assertNotEqual(self.path.read_bytes(), first)
        self.assertEqual(DemoVault(self.path, self.master).get("demo"), "same value")

    def test_damaged_vault_is_rejected_before_decryption(self):
        DemoVault(self.path, self.master, create=True).set("test", "example data")
        blob = self.path.read_bytes()
        # 依次模拟空文件、截断、版本错误、密文或认证标签损坏。
        for damaged in (b"", blob[:10], b"?" + blob[1:], blob[:-33] + blob[-32:], blob[:-1]):
            with self.subTest(length=len(damaged)), patch("pw._xor_stream") as decrypt:
                self.path.write_bytes(damaged)
                with self.assertRaises(ValueError):
                    DemoVault(self.path, self.master, create=True)
                decrypt.assert_not_called()
                self.assertEqual(self.path.read_bytes(), damaged)

    def test_failed_write_preserves_original(self):
        vault = DemoVault(self.path, self.master, create=True)
        vault.set("demo", "original")
        before = self.path.read_bytes()
        with patch("pw.os.replace", side_effect=OSError("模拟写入失败")):
            with self.assertRaises(OSError):
                vault.set("demo", "replacement")
        self.assertEqual(vault.get("demo"), "original")
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_stale_session_does_not_overwrite_updates(self):
        first = DemoVault(self.path, self.master, create=True)
        first.set("demo", "first")
        second = DemoVault(self.path, self.master)
        first.set("demo", "updated")
        with self.assertRaisesRegex(ValueError, "文件已变更"):
            second.set("demo", "outdated")
        self.assertEqual(DemoVault(self.path, self.master).get("demo"), "updated")

    def test_missing_file_and_empty_fields(self):
        with self.assertRaisesRegex(ValueError, "不存在"):
            DemoVault(self.path, self.master)
        with self.assertRaisesRegex(ValueError, "主密码"):
            DemoVault(self.path, "", create=True)
        vault = DemoVault(self.path, self.master, create=True)
        for name, value in [(" ", "ok"), ("two\nlines", "ok"), ("test", "")]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                vault.set(name, value)
        self.assertFalse(self.path.exists())

    def test_refuses_directory_and_symbolic_link(self):
        with self.assertRaisesRegex(ValueError, "普通文件"):
            DemoVault(self.path.parent, self.master, create=True)
        if os.name == "posix":
            link = self.path.with_name("link")
            link.symlink_to(self.path)
            with self.assertRaisesRegex(ValueError, "符号链接"):
                DemoVault(link, self.master, create=True)
            self.assertFalse(self.path.exists())

    def test_initial_password_mismatch_leaves_no_file(self):
        args = ["pw.py", "--vault-set", "demo", "--vault-file", str(self.path)]
        passwords = ["demo-first", "demo-different"]
        errors = StringIO()
        with patch("sys.argv", args), patch("sys.stdin.isatty", return_value=True):
            with patch("pw.getpass.getpass", side_effect=passwords), redirect_stderr(errors):
                with self.assertRaises(SystemExit) as failure:
                    main()
        self.assertEqual(failure.exception.code, 2)
        self.assertIn("不一致", errors.getvalue())
        for password in passwords:
            self.assertNotIn(password, errors.getvalue())
        self.assertFalse(self.path.exists())


class CommandLineTests(unittest.TestCase):
    def run_pw(self, *args, stdin=""):
        return subprocess.run(
            [sys.executable, Path(__file__).with_name("pw.py"), *args],
            input=stdin, capture_output=True, text=True, timeout=5,
        )

    def test_default(self):
        result = self.run_pw()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout, r"^\S{20}\n\Z")

    def test_help_documents_modes_and_demo_warning(self):
        result = self.run_pw("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        for text in ("--check", "--passphrase", "--vault-set", "--vault-get",
                     "--vault-list", "--vault-file", "非生产"):
            self.assertIn(text, result.stdout)

    def test_digits_only(self):
        result = self.run_pw("-l", "16", "--no-lower", "--no-upper", "--no-symbols")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout, r"^[0-9]{16}\n\Z")

    def test_passphrase_and_check(self):
        result = self.run_pw("--passphrase")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout, r"^[a-z]{4}(-[a-z]{4}){7}\n\Z")
        check = self.run_pw("--check", stdin=result.stdout)
        self.assertEqual(check.returncode, 0, check.stderr)
        self.assertIn("80.0 bits", check.stdout)
        self.assertIn("1024 个词", check.stdout)
        self.assertNotIn(result.stdout.strip(), check.stdout + check.stderr)

    def test_custom_passphrase(self):
        result = self.run_pw("--passphrase", "--words", "5", "--separator", "_")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout, r"^[a-z]{4}(_[a-z]{4}){4}\n\Z")

    def test_invalid_passphrase_arguments(self):
        for args in [
            ("--passphrase", "-w", "0"), ("--passphrase", "-w", "abc"),
            ("--passphrase", "--check"), ("--passphrase", "--no-digits"),
            ("--passphrase", "-l", "20"), ("-s", "_"), ("-w", "5"),
        ]:
            with self.subTest(args=args):
                result = self.run_pw(*args)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("Traceback", result.stderr)

    def test_check_does_not_print_password(self):
        password = "P@ssw0rd2026!"
        result = self.run_pw("--check", stdin=password + "\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(password, result.stdout + result.stderr)
        self.assertIn("强度 弱", result.stdout)
        self.assertIn("85.2 bits", result.stdout)
        self.assertIn("常见弱密码", result.stdout)

    def test_interactive_check_uses_hidden_input(self):
        password = "interactive-demo-only"
        output, errors = StringIO(), StringIO()
        with patch("sys.argv", ["pw.py", "--check"]), patch("sys.stdin.isatty", return_value=True):
            with patch("pw.getpass.getpass", return_value=password) as read_hidden:
                with redirect_stdout(output), redirect_stderr(errors):
                    main()
        read_hidden.assert_called_once()
        self.assertIn("估算熵", output.getvalue())
        self.assertNotIn(password, output.getvalue() + errors.getvalue())

    def test_check_requires_input_and_rejects_generation_options(self):
        for args in [(), ("-l", "20"), ("--no-symbols",)]:
            with self.subTest(args=args):
                result = self.run_pw("--check", *args, stdin="test\n" if args else "")
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("Traceback", result.stderr)

    def test_vault_across_processes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cli.vault"
            args = ("--vault-file", path)
            master, value = "demo-only-master", "demo-only-value"
            stored = self.run_pw(*args, "--vault-set", "样例", stdin=f"{master}\n{value}\n")
            self.assertEqual(stored.returncode, 0, stored.stderr)
            self.assertIn("非生产", stored.stderr)
            self.assertEqual(stored.stdout, "")
            self.assertNotIn(value, stored.stderr)
            self.assertNotIn(master, stored.stderr)

            listed = self.run_pw(*args, "--vault-list", stdin=master + "\n")
            self.assertEqual(listed.returncode, 0, listed.stderr)
            self.assertEqual(listed.stdout, "样例\n")
            self.assertNotIn(value, listed.stderr)
            loaded = self.run_pw(*args, "--vault-get", "样例", stdin=master + "\n")
            self.assertEqual(loaded.returncode, 0, loaded.stderr)
            self.assertEqual(loaded.stdout, value + "\n")
            self.assertNotIn(master, loaded.stdout + loaded.stderr)

            before = path.read_bytes()
            for action in ("--vault-get", "--vault-set"):
                with self.subTest(action=action):
                    result = self.run_pw(*args, action, "样例", stdin="wrong-master\nnew-value\n")
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("主密码错误", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertNotIn(value, result.stderr)
                    self.assertEqual(path.read_bytes(), before)

    def test_vault_rejects_conflicting_options_and_incomplete_input(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.vault"
            for args in [(), ("--vault-list", "--check"), ("--vault-get", "name", "-l", "8"),
                         ("--vault-set", "incomplete")]:
                with self.subTest(args=args):
                    result = self.run_pw("--vault-file", path, *args, stdin="demo-master\n")
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, "")
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertFalse(path.exists())

    def test_invalid_arguments(self):
        for length in ("abc", "2"):
            with self.subTest(length=length):
                result = self.run_pw("--length", length)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
