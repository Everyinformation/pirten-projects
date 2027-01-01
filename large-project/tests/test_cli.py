import contextlib
from concurrent.futures import ThreadPoolExecutor
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from treeledger.cli import main


PROJECT = Path(__file__).resolve().parents[1]


class CommandTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "资料\tset"
        self.root.mkdir()
        self.db = self.base / "history #1?.sqlite3"

    def command(self, *args, status=0):
        # -S keeps site packages out of the command's import path.
        result = subprocess.run(
            [sys.executable, "-B", "-S", "-m", "treeledger", "--db", self.db, *args],
            cwd=PROJECT, capture_output=True, encoding="utf-8", timeout=10,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        if status == 2:
            self.assertEqual(result.stdout, "")
            self.assertTrue(result.stderr)
            self.assertNotIn("Traceback", result.stderr)
        else:
            self.assertEqual(result.stderr, "")
        return result.stdout

    def test_persist_history_and_compare_after_source_removal(self):
        (self.root / "a").write_bytes(b"old")
        (self.root / "b").write_bytes(b"gone")
        (self.root / "same").write_bytes(b"!")
        old = self.command("capture", self.root).strip()
        self.assertEqual(old, "1")
        (self.root / "a").write_bytes(b"new")
        (self.root / "b").unlink()
        (self.root / "c\nfile").write_bytes(b"")
        new = self.command("capture", self.root).strip()
        self.assertEqual(new, "2")
        shutil.rmtree(self.root)

        header, first, second = self.command("history").splitlines()
        self.assertEqual(header, "id\tcaptured_at\tfiles\tbytes\troot")
        for line, id_, size in ((first, old, "8"), (second, new, "4")):
            number, _, count, total, root = line.split("\t")
            self.assertEqual((number, count, total), (id_, "3", size))
            self.assertEqual(json.loads(root), str(self.root.resolve()))

        text = self.command("diff", old, new, status=1)
        self.assertEqual(text.splitlines(), ['modified\t"a"', 'removed\t"b"', 'added\t"c\\nfile"'])
        data = json.loads(self.command("diff", old, new, "--format", "json", status=1))
        self.assertEqual(data, {
            "old": 1,
            "new": 2,
            "changes": [
                {"kind": "modified", "path": "a"},
                {"kind": "removed", "path": "b"},
                {"kind": "added", "path": "c\nfile"},
            ],
        })

    def test_unchanged_copy_keeps_independent_id(self):
        (self.root / "a").write_bytes(b"\0")
        copy = self.base / "copy"
        shutil.copytree(self.root, copy)
        old = self.command("capture", self.root).strip()
        new = self.command("capture", copy).strip()
        self.assertNotEqual(old, new)
        self.assertEqual(self.command("diff", old, new), "No changes.\n")
        data = self.command("diff", new, new, "--format", "json")
        self.assertEqual(json.loads(data)["changes"], [])

    def test_config_and_flags_merge_and_stored_policy_outlives_config(self):
        config = self.base / "rules.toml"
        config.write_text(
            '[scan]\nexclude = ["*.log", "*.tmp"]\nexclude_dirs = ["cache/"]\n',
            encoding="utf-8",
        )
        for name in ("note", "a.log", "b.tmp", "c.bin", "cache/d", "out/e"):
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b"keep")
        old = self.command(
            "capture", self.root, "--config", config, "--exclude", "*.bin",
            "--exclude", "*.tmp", "--exclude-dir", "out",
        ).strip()
        config.unlink()
        new = self.command(
            "capture", self.root, "--exclude-dir", "out/", "--exclude-dir", "cache",
            "--exclude", "*.bin", "--exclude", "*.tmp", "--exclude", "*.log",
        ).strip()
        header, first, second = self.command("history", "--show-policy").splitlines()
        self.assertTrue(header.endswith("\tpolicy"))
        for line in (first, second):
            fields = line.split("\t")
            self.assertEqual(fields[2:4], ["1", "4"])
            self.assertEqual(json.loads(fields[5]), {
                "version": 1, "exclude": ["*.bin", "*.log", "*.tmp"],
                "exclude_dirs": ["cache", "out"],
            })
        self.assertEqual(self.command("diff", old, new), "No changes.\n")

    def test_policy_conflict_requires_explicit_comparison(self):
        (self.root / "a.log").touch()
        self.command("capture", self.root)
        self.command("capture", self.root, "--exclude", "*.log")
        args = ["diff", "1", "2", "--format", "json"]
        code, stdout, stderr = self.embedded(args)
        self.assertEqual((code, stdout), (2, ""))
        self.assertIn("--allow-policy-mismatch", stderr)
        code, stdout, stderr = self.embedded([*args, "--allow-policy-mismatch"])
        self.assertEqual(code, 1)
        self.assertIn("warning", stderr)
        self.assertEqual(json.loads(stdout)["changes"], [{"kind": "removed", "path": "a.log"}])

    def test_invalid_policies_fail_before_writing(self):
        config = self.base / "rules.toml"
        config.write_text('[scan]\nexclude = []\n', encoding="utf-8")
        for options in (
            ["--exclude-dir", "../outside"], ["--exclude", ""],
            ["--exclude", "/tmp/x"], ["--exclude", "!keep"],
            ["--config", str(config), "--config", str(config)],
        ):
            with self.subTest(options=options):
                code, stdout, stderr = self.embedded(["capture", str(self.root), *options])
                self.assertEqual((code, stdout), (2, ""))
                self.assertTrue(stderr)
                self.assertFalse(self.db.exists())
        self.command("capture", self.root, "--config", config)
        config.write_text('[scan]\nexclude_dirs = ["dir/../x"]\n', encoding="utf-8")
        self.command("capture", self.root, "--config", config, "--exclude", "*", status=2)
        self.assertEqual(len(self.command("history").splitlines()), 2)

    def test_exclusion_cannot_bypass_database_location_check(self):
        self.db = self.root / "excluded" / "db.sqlite3"
        self.db.parent.mkdir()
        self.command("capture", self.root, "--exclude-dir", "excluded", status=2)
        self.assertFalse(self.db.exists())

    def test_concurrent_first_writers_keep_distinct_complete_snapshots(self):
        (self.root / "record").write_bytes(b"abc")
        with ThreadPoolExecutor(max_workers=4) as pool:
            jobs = [pool.submit(self.command, "capture", self.root) for _ in range(4)]
            ids = sorted(int(job.result()) for job in jobs)
        self.assertEqual(ids, [1, 2, 3, 4])
        history = self.command("history").splitlines()[1:]
        self.assertEqual([line.split("\t")[2:4] for line in history], [["1", "3"]] * 4)

    def test_failures_leave_no_database_or_partial_history(self):
        self.command("history", status=2)
        self.command("capture", self.base / "missing", status=2)
        self.command("capture", self.base, status=2)
        self.assertFalse(self.db.exists())
        self.assertEqual(self.command("capture", self.root), "1\n")
        self.command("capture", self.root / "missing", status=2)
        self.command("diff", "1", "2", status=2)
        self.assertEqual(len(self.command("history").splitlines()), 2)

    def embedded(self, argv, reporters=None):
        output = io.StringIO()
        error = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(error):
            code = main(["--db", str(self.db), *argv], reporters=reporters)
        return code, output.getvalue(), error.getvalue()

    def test_custom_format_is_injected_per_call(self):
        def early_exit(report):
            sys.exit(0)

        self.command("capture", self.root)
        (self.root / "new").touch()
        self.command("capture", self.root)
        argv = ["diff", "1", "2", "--format", "count"]
        result = self.embedded(argv, {"count": lambda report: str(len(report.changes))})
        self.assertEqual(result, (1, "1\n", ""))
        for registry in (None, {"count": lambda report: None}, {"count": early_exit}, {"text": str}):
            with self.subTest(registry=registry):
                code, stdout, stderr = self.embedded(argv, registry)
                self.assertEqual((code, stdout), (2, ""))
                self.assertTrue(stderr)

    def test_parser_status_codes(self):
        for argv in ([], ["capture", ""], ["diff", "0", "1"], ["diff", "1", str(2**63)]):
            with self.subTest(argv=argv):
                code, stdout, stderr = self.embedded(argv)
                self.assertEqual((code, stdout), (2, ""))
                self.assertIn("usage:", stderr)
        code, stdout, stderr = self.embedded(["--help"])
        self.assertEqual((code, stderr), (0, ""))
        self.assertIn("capture", stdout)
        self.assertFalse(self.db.exists())

    def test_unexpected_argument_cannot_add_diagnostic_lines(self):
        code, stdout, stderr = self.embedded(["history", "mistake\nextra\x1b"])
        self.assertEqual((code, stdout), (2, ""))
        self.assertIn(r"mistake\nextra\u001b", stderr)
