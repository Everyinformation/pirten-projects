"""CLI validation tests for the synthetic benchmark."""

import os
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parent


class BenchRepeatValidationTests(unittest.TestCase):
    def run_bench(self, repeat: str) -> subprocess.CompletedProcess[str]:
        environment = os.environ.copy()
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        return subprocess.run(
            [sys.executable, str(ROOT / "bench.py"), "--repeat", repeat],
            cwd=ROOT,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_repeat_defaults_to_one_and_accepts_positive_integer(self) -> None:
        import bench

        self.assertEqual(bench.parse_args([]).repeat, 1)
        self.assertEqual(bench.parse_args(["--repeat", "3"]).repeat, 3)

    def test_invalid_repeat_exits_before_running_benchmark(self) -> None:
        for value in ("0", "-1", "not-an-integer"):
            with self.subTest(repeat=value):
                completed = self.run_bench(value)

                self.assertEqual(completed.returncode, 2)
                self.assertIn("usage:", completed.stderr)
                combined_output = completed.stdout + completed.stderr
                self.assertNotIn("MarkdownChunker benchmark", combined_output)
                self.assertNotIn("large-table", combined_output)


if __name__ == "__main__":
    unittest.main()
