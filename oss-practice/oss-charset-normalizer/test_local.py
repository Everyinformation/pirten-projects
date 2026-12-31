"""本地 unittest，覆盖 charset-normalizer 的核心接口。"""

from codecs import BOM_UTF8
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

# 测试仓库内的源码，不依赖环境中安装的其他版本。
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from charset_normalizer import (  # noqa: E402
    detect,
    from_bytes,
    from_fp,
    from_path,
    is_binary,
)
from charset_normalizer.models import CharsetMatches  # noqa: E402


class CharsetNormalizerLocalTests(unittest.TestCase):
    def test_from_bytes_basic(self) -> None:
        text = "你好，世界！ Hello"
        matches = from_bytes(text.encode("utf-8"))
        best = matches.best()

        self.assertIsNotNone(best)
        self.assertEqual(best.encoding, "utf_8")
        self.assertEqual(str(best), text)
        self.assertTrue(matches)

    def test_from_path_and_from_fp(self) -> None:
        text = "Café déjà vu"
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "sample.txt"
            path.write_bytes(text.encode("utf-8"))

            from_path_match = from_path(path, cp_isolation=["utf_8"]).best()
            self.assertIsNotNone(from_path_match)
            self.assertEqual(from_path_match.encoding, "utf_8")
            self.assertEqual(str(from_path_match), text)

            with path.open("rb") as file_pointer:
                from_fp_match = from_fp(
                    file_pointer, cp_isolation=["utf_8"]
                ).best()
                self.assertIsNotNone(from_fp_match)
                self.assertEqual(from_fp_match.encoding, "utf_8")
                self.assertEqual(str(from_fp_match), text)
                self.assertFalse(file_pointer.closed)

    def test_is_binary(self) -> None:
        self.assertFalse(is_binary("普通文本".encode("utf-8")))
        binary_payload = b"\x00\x01\x02\x03\xff\xfe" * 100
        self.assertTrue(is_binary(binary_payload))

    def test_detect_legacy_shape(self) -> None:
        text = "The quick brown fox jumps over the lazy dog. " * 5
        result = detect(text.encode("ascii"))

        self.assertEqual(set(result), {"encoding", "language", "confidence"})
        self.assertEqual(result["encoding"], "ascii")
        self.assertIsInstance(result["language"], str)
        self.assertIsInstance(result["confidence"], float)

    def test_result_collection_and_output(self) -> None:
        text = "Résumé"
        matches = from_bytes(text.encode("utf-8"), cp_isolation=["utf_8"])
        best = matches.best()

        self.assertIsNotNone(best)
        self.assertEqual(matches[0], matches["utf_8"])
        self.assertEqual(best.output("utf-8").decode("utf-8"), text)
        self.assertEqual(best.could_be_from_charset, ["utf_8"])

    def test_empty_and_invalid_inputs(self) -> None:
        empty_matches = from_bytes(b"")
        empty_match = empty_matches.best()

        self.assertIsNotNone(empty_match)
        self.assertEqual(empty_match.encoding, "utf_8")
        self.assertEqual(str(empty_match), "")
        self.assertFalse(is_binary(b""))

        empty_bytearray_match = from_bytes(bytearray()).best()
        self.assertIsNotNone(empty_bytearray_match)
        self.assertEqual(empty_bytearray_match.encoding, "utf_8")

        with self.assertRaises(TypeError):
            from_bytes(None)  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            detect(None)  # type: ignore[arg-type]

    def test_extreme_parameters_and_empty_collection(self) -> None:
        matches = from_bytes(
            b"ASCII boundary",
            steps=999,
            chunk_size=1,
            threshold=1.0,
            language_threshold=1.0,
            cp_isolation=["ascii"],
        )
        best = matches.best()

        self.assertIsNotNone(best)
        self.assertEqual(best.encoding, "ascii")
        self.assertEqual(str(best), "ASCII boundary")

        empty_matches = CharsetMatches()
        self.assertFalse(empty_matches)
        self.assertEqual(len(empty_matches), 0)
        self.assertIsNone(empty_matches.best())
        self.assertIsNone(empty_matches.first())
        with self.assertRaises(KeyError):
            empty_matches["utf_8"]

    def test_error_paths(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            missing_path = Path(temporary_directory) / "missing.txt"
            with self.assertRaises(FileNotFoundError):
                from_path(missing_path)

        match = from_bytes(b"valid text").best()
        self.assertIsNotNone(match)
        with self.assertRaises(LookupError):
            match.output("definitely_not_a_codec")
        with self.assertRaises(ValueError):
            match.add_submatch(match)

        matches = CharsetMatches()
        with self.assertRaises(ValueError):
            matches.append(object())  # type: ignore[arg-type]

        no_codec_matches = from_bytes(
            b"valid text",
            cp_isolation=["definitely_not_a_codec"],
            enable_fallback=False,
        )
        self.assertFalse(no_codec_matches)
        self.assertIsNone(no_codec_matches.best())

    def test_composed_json_report(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            workspace = Path(temporary_directory)
            shutil.copyfile(
                PROJECT_ROOT / "data" / "sample-french-1.txt",
                workspace / "legacy_french.txt",
            )
            shutil.copyfile(
                PROJECT_ROOT / "data" / "sample-french.txt",
                workspace / "unicode_french.txt",
            )

            report = []
            for path in sorted(workspace.glob("*.txt")):
                match = from_path(path).best()
                report.append(
                    {
                        "file": path.name,
                        "encoding": match.encoding if match else None,
                        "language": match.language if match else "Unknown",
                    }
                )

            decoded_report = json.loads(
                json.dumps(report, ensure_ascii=False)
            )
            self.assertEqual(
                decoded_report,
                [
                    {
                        "file": "legacy_french.txt",
                        "encoding": "cp1252",
                        "language": "French",
                    },
                    {
                        "file": "unicode_french.txt",
                        "encoding": "utf_8",
                        "language": "French",
                    },
                ],
            )

    def test_uncommon_option_combinations(self) -> None:
        payload = (PROJECT_ROOT / "data" / "sample-french.txt").read_bytes()
        common_options = {
            "cp_isolation": ["utf_8"],
            "steps": 5,
            "chunk_size": 512,
            "threshold": 0.2,
            "preemptive_behaviour": False,
            "enable_fallback": False,
        }

        strict_match = from_bytes(
            payload, language_threshold=1.0, **common_options
        ).best()
        relaxed_match = from_bytes(
            payload, language_threshold=0.01, **common_options
        ).best()
        excluded_matches = from_bytes(
            payload,
            cp_isolation=["utf_8"],
            cp_exclusion=["utf_8"],
            enable_fallback=False,
        )

        self.assertIsNotNone(strict_match)
        self.assertIsNotNone(relaxed_match)
        self.assertEqual(strict_match.language, "Unknown")
        self.assertEqual(strict_match.coherence, 0.0)
        self.assertEqual(relaxed_match.language, "French")
        self.assertGreater(relaxed_match.coherence, 0.0)
        self.assertFalse(excluded_matches)
        self.assertIsNone(excluded_matches.best())

    def test_multiple_encoding_cases(self) -> None:
        cases = [
            ("ascii", b"plain ASCII text", "ascii", "plain ASCII text", False),
            (
                "utf8_cjk",
                "你好，世界！".encode("utf-8"),
                "utf_8",
                "你好，世界！",
                False,
            ),
            (
                "utf8_bom",
                BOM_UTF8 + "Café".encode("utf-8"),
                "utf_8",
                "Café",
                True,
            ),
        ]

        for name, payload, expected_encoding, expected_text, expected_bom in cases:
            with self.subTest(name=name):
                match = from_bytes(
                    payload, cp_isolation=[expected_encoding]
                ).best()
                self.assertIsNotNone(match)
                self.assertEqual(match.encoding, expected_encoding)
                self.assertEqual(str(match), expected_text)
                self.assertEqual(match.bom, expected_bom)

    def test_multiple_binary_classification_cases(self) -> None:
        cases = [
            ("empty", b"", False),
            ("ascii_text", b"plain ASCII text", False),
            ("utf8_bom_text", BOM_UTF8 + "Café".encode("utf-8"), False),
            ("binary_bytes", b"\x00\x01\x02\x03\xff\xfe" * 100, True),
        ]

        for name, payload, expected in cases:
            with self.subTest(name=name):
                self.assertEqual(is_binary(payload), expected)


if __name__ == "__main__":
    unittest.main(verbosity=2)
