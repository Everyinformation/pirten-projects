"""离线测试本仓库的 wheel.wheelfile 公开接口和本地示例。"""

import base64
import csv
import gzip
import hashlib
import json
import stat
import sys
import unittest
from contextlib import nullcontext, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile

SRC = Path(__file__).resolve().parent / "src"
sys.path.insert(0, str(SRC))
from wheel import wheelfile
from wheel.wheelfile import WHEEL_INFO_RE, WheelError, WheelFile

if Path(wheelfile.__file__).resolve() != SRC / "wheel" / "wheelfile.py":
    raise ImportError("测试必须使用当前仓库的 src/wheel/wheelfile.py")

with patch.object(sys, "path", [str(SRC.parent), *sys.path]):
    from examples_local import ex05_compose, ex06_options


class TestWheelFile(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.root / "demo-1.0-py3-none-any.whl"
        self.record = "demo-1.0.dist-info/RECORD"

    def test_filename_with_build_tag(self) -> None:
        match = WHEEL_INFO_RE.fullmatch("demo-1.0-2a-py3-none-any.whl")
        self.assertIsNotNone(match)
        self.assertEqual(match.group("name", "ver", "build"), ("demo", "1.0", "2a"))
        self.assertEqual(match.group("pyver", "abi", "plat"), ("py3", "none", "any"))

    def test_writestr_and_read(self) -> None:
        with WheelFile(self.path, "w") as wheel:
            wheel.writestr("demo.py", 'message = "你好"\n')
        with WheelFile(self.path) as wheel:
            self.assertIsNone(wheel.parsed_filename.group("build"))
            self.assertEqual(wheel.dist_info_path, "demo-1.0.dist-info")
            self.assertEqual(wheel.record_path, self.record)
            self.assertEqual(wheel.read("demo.py").decode(), 'message = "你好"\n')
            self.assertEqual(wheel.getinfo("demo.py").compress_type, ZIP_DEFLATED)

    def test_unicode_members_and_record_by_compression(self) -> None:
        # 将 NFC 和 NFD 路径放进同一个归档，确认它们能独立读回。
        cases = [
            ("demo/caf\u00e9.txt", "你好，caf\u00e9！🌍"),
            ("demo/cafe\u0301.txt", "你好，cafe\u0301！🌍"),
            ("demo/文案/说明, 第 1 版.txt", "版本一\n"),
            ('demo/数据/"标题".txt', "第一行\r\n第二行"),
            ("demo/表情🌍.txt", "🌍"),
            ("demo/空文件.txt", ""),
        ]
        for compression in (ZIP_STORED, ZIP_DEFLATED):
            with WheelFile(self.path, "w", compression=compression) as wheel:
                for name, text in cases:
                    wheel.writestr(name, text)

            with WheelFile(self.path) as wheel:
                record = wheel.read(self.record).decode("utf-8")
                rows = csv.reader(StringIO(record, newline=""))
                entries = {path: (digest, size) for path, digest, size in rows}
                for name, text in cases:
                    with self.subTest(compression=compression, name=ascii(name)):
                        data = text.encode("utf-8")
                        self.assertEqual(wheel.getinfo(name).compress_type, compression)
                        self.assertEqual(wheel.read(name), data)
                        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest())
                        expected = "sha256=" + digest.decode("ascii").rstrip("=")
                        self.assertEqual(entries[name], (expected, str(len(data))))

    def test_write_file_and_open_stream(self) -> None:
        source = self.root / "source.bin"
        source.write_bytes(b"\x00\x01\xfe\xff")
        with WheelFile(self.path, "w") as wheel:
            wheel.write(str(source), arcname="demo/data.bin")
        with WheelFile(self.path) as wheel, wheel.open("demo/data.bin") as stream:
            self.assertEqual(stream.read(2), b"\x00\x01")
            self.assertEqual(stream.read(), b"\xfe\xff")

    def test_stored_compression(self) -> None:
        with WheelFile(self.path, "w", compression=ZIP_STORED) as wheel:
            wheel.writestr("demo.py", b"x = 1\n")
        with ZipFile(self.path) as archive:
            for name in ("demo.py", self.record):
                self.assertEqual(archive.getinfo(name).compress_type, ZIP_STORED)

    def test_write_files_replaces_old_record(self) -> None:
        tree = self.root / "unpacked"
        data = tree / "demo/data/summary.txt"
        data.parent.mkdir(parents=True)
        data.write_bytes(b"summary")
        old_record = tree / self.record
        old_record.parent.mkdir()
        old_record.write_bytes(b"obsolete,,\n")

        with WheelFile(self.path, "w") as wheel:
            wheel.write_files(str(tree))
        with WheelFile(self.path) as wheel:
            self.assertCountEqual(
                wheel.namelist(), ["demo/data/summary.txt", self.record]
            )
            self.assertEqual(wheel.read("demo/data/summary.txt"), b"summary")
            self.assertNotIn(b"obsolete", wheel.read(self.record))

    def test_close_records_sha256_and_byte_count(self) -> None:
        name = "demo/说明, 版本.txt"
        data = "版本一".encode("utf-8")
        with WheelFile(self.path, "w") as wheel:
            wheel.writestr(name, data)

        # 独立读取 CSV，核对摘要、字节数和 RECORD 自身的空字段。
        with ZipFile(self.path) as archive:
            rows = list(csv.reader(archive.read(self.record).decode().splitlines()))
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=")
        self.assertEqual(
            rows,
            [
                [name, f"sha256={digest.decode('ascii')}", str(len(data))],
                [self.record, "", ""],
            ],
        )

    def test_invalid_filename(self) -> None:
        with self.assertRaisesRegex(WheelError, "Bad wheel filename"):
            WheelFile(self.root / "demo.whl", "w")

    def test_missing_record(self) -> None:
        with ZipFile(self.path, "w") as archive:
            archive.writestr("demo.py", b"")
        with self.assertRaisesRegex(WheelError, "Missing .*RECORD"):
            WheelFile(self.path)

    def test_read_rejects_content_that_differs_from_record(self) -> None:
        with WheelFile(self.path, "w") as wheel:
            wheel.writestr("demo.py", b"x = 1\n")
        with ZipFile(self.path) as archive:
            record = archive.read(self.record)

        # 模拟文件更新后仍沿用旧清单的归档。
        with ZipFile(self.path, "w") as archive:
            archive.writestr("demo.py", b"x = 2\n")
            archive.writestr(self.record, record)
        with WheelFile(self.path) as wheel:
            with self.assertRaisesRegex(WheelError, "Hash mismatch"):
                wheel.read("demo.py")

    def test_empty_and_none_paths(self) -> None:
        with self.assertRaisesRegex(WheelError, "Bad wheel filename"):
            WheelFile("")
        with self.assertRaises(TypeError):
            WheelFile(None)

    def test_empty_members_have_zero_size_and_a_hash(self) -> None:
        with WheelFile(self.path, "w") as wheel:
            wheel.writestr("empty.txt", "")
            wheel.writestr("empty.bin", b"")

        with WheelFile(self.path) as wheel:
            rows = csv.reader(wheel.read(self.record).decode().splitlines())
            records = {name: (digest, size) for name, digest, size in rows}
            for name in ("empty.txt", "empty.bin"):
                with self.subTest(name=name):
                    self.assertEqual(wheel.read(name), b"")
                    digest, size = records[name]
                    self.assertRegex(digest, r"^sha256=[A-Za-z0-9_-]{43}$")
                    self.assertEqual(size, "0")

    def test_empty_directory_produces_no_record(self) -> None:
        empty = self.root / "empty"
        empty.mkdir()
        with WheelFile(self.path, "w") as wheel:
            wheel.write_files(str(empty))
        with ZipFile(self.path) as archive:
            self.assertEqual(archive.namelist(), [])
        with self.assertRaisesRegex(WheelError, "Missing .*RECORD"):
            WheelFile(self.path)

    def test_empty_record_or_digest_prevents_read(self) -> None:
        for record in ("", "demo.py,,0\n"):
            with self.subTest(record=record):
                with ZipFile(self.path, "w") as archive:
                    archive.writestr("demo.py", b"")
                    archive.writestr(self.record, record)
                with WheelFile(self.path) as wheel:
                    with self.assertRaisesRegex(WheelError, "No hash found"):
                        wheel.read("demo.py")

    def test_none_payload_is_rejected_without_adding_a_member(self) -> None:
        with WheelFile(self.path, "w") as wheel:
            with self.assertRaises(TypeError):
                wheel.writestr("missing.txt", None)
            wheel.writestr("empty.txt", b"")
        with WheelFile(self.path) as wheel:
            self.assertCountEqual(wheel.namelist(), ["empty.txt", self.record])
            self.assertNotIn(b"missing.txt", wheel.read(self.record))

    def test_timestamp_before_zip_epoch_is_clamped(self) -> None:
        # ZIP 时间戳最早只能表示 1980-01-01。
        with patch.dict("os.environ", SOURCE_DATE_EPOCH="0"):
            with WheelFile(self.path, "w") as wheel:
                wheel.writestr("demo.py", b"x = 1\n")
        with ZipFile(self.path) as archive:
            for name in ("demo.py", self.record):
                self.assertEqual(archive.getinfo(name).date_time, (1980, 1, 1, 0, 0, 0))

    def test_large_member_with_one_byte_final_chunk(self) -> None:
        data = bytes(range(256)) * 4096 + b"!"
        with WheelFile(self.path, "w") as wheel:
            wheel.writestr("large.bin", data)
        with WheelFile(self.path) as wheel, wheel.open("large.bin") as stream:
            self.assertEqual(stream.read(0), b"")
            self.assertEqual(stream.read(1024 * 1024), data[:-1])
            self.assertEqual(stream.read(1024 * 1024), b"!")
            self.assertEqual(stream.read(), b"")

    def test_missing_archive(self) -> None:
        with self.assertRaises(FileNotFoundError):
            WheelFile(self.path)

    def test_non_zip_content(self) -> None:
        self.path.write_bytes(b"plain text")
        with self.assertRaises(BadZipFile):
            WheelFile(self.path)

    def test_invalid_mode_does_not_create_archive(self) -> None:
        with self.assertRaises(ValueError):
            WheelFile(self.path, mode="invalid")
        self.assertFalse(self.path.exists())

    def test_write_missing_source_leaves_no_record_entry(self) -> None:
        with WheelFile(self.path, "w") as wheel:
            wheel.writestr("demo.py", b"x = 1\n")
            with self.assertRaises(FileNotFoundError):
                wheel.write(str(self.root / "missing.txt"), "demo/missing.txt")
        with WheelFile(self.path) as wheel:
            self.assertNotIn("demo/missing.txt", wheel.namelist())
            self.assertNotIn(b"demo/missing.txt", wheel.read(self.record))
            self.assertEqual(wheel.read("demo.py"), b"x = 1\n")

    def _write_custom_record(self, record: str | bytes) -> None:
        # 用标准库直接构造异常清单，避免 WheelFile 自动重建 RECORD。
        with ZipFile(self.path, "w") as archive:
            archive.writestr("demo.py", b"")
            archive.writestr(self.record, record)

    def test_malformed_record_rows(self) -> None:
        for row in ("demo.py,\n", "demo.py,,0,extra\n", "demo.py,sha256,0\n"):
            with self.subTest(row=row):
                self._write_custom_record(row)
                with self.assertRaises(ValueError):
                    WheelFile(self.path)

    def test_non_utf8_record(self) -> None:
        self._write_custom_record(b"demo\xff.py,,0\n")
        with self.assertRaises(UnicodeDecodeError):
            WheelFile(self.path)

    def test_unknown_record_hash_algorithm(self) -> None:
        self._write_custom_record("demo.py,unknown=AAAA,0\n")
        with self.assertRaisesRegex(WheelError, "Unsupported hash algorithm: unknown"):
            WheelFile(self.path)

    def test_weak_record_hash_algorithms(self) -> None:
        for algorithm in ("md5", "sha1"):
            with self.subTest(algorithm=algorithm):
                self._write_custom_record(f"demo.py,{algorithm}=AAAA,0\n")
                message = rf"Weak hash algorithm \({algorithm}\)"
                with self.assertRaisesRegex(WheelError, message):
                    WheelFile(self.path)


class TestEx05Compose(unittest.TestCase):
    def test_main_prints_json_summary(self) -> None:
        with redirect_stdout(StringIO()) as output:
            ex05_compose.main()
        self.assertIn("生成月度报表", output.getvalue())
        self.assertEqual(
            json.loads(output.getvalue()),
            {
                "name": "reportkit",
                "version": "1.0",
                "summary": "生成月度报表",
                "requires_python": ">=3.11",
                "dependencies": ["tablekit>=2.0", "chartkit>=1.1"],
                "tags": ["py3-none-any"],
            },
        )

    def _make_wheel(self, extra_fields: str = "") -> Path:
        root = Path(self.enterContext(TemporaryDirectory()))
        path = root / "demo-2.0-py2.py3-none-any.whl"
        with WheelFile(path, "w") as wheel:
            wheel.writestr(
                f"{wheel.dist_info_path}/METADATA",
                "Metadata-Version: 2.1\nName: demo\nVersion: 2.0\n"
                f"{extra_fields}\n",
            )
            wheel.writestr(
                f"{wheel.dist_info_path}/WHEEL",
                "Wheel-Version: 1.0\nRoot-Is-Purelib: true\n"
                "Tag: py2-none-any\nTag: py3-none-any\n\n",
            )
        return path

    def test_repeated_dependencies_and_tags_keep_their_order(self) -> None:
        path = self._make_wheel("Requires-Dist: zlibkit>=2\nRequires-Dist: abc<3\n")
        summary = ex05_compose.summarize(path)
        self.assertEqual(summary["dependencies"], ["zlibkit>=2", "abc<3"])
        self.assertEqual(summary["tags"], ["py2-none-any", "py3-none-any"])

    def test_missing_optional_metadata(self) -> None:
        summary = ex05_compose.summarize(self._make_wheel())
        self.assertEqual(summary["name"], "demo")
        self.assertEqual(summary["version"], "2.0")
        self.assertIsNone(summary["summary"])
        self.assertIsNone(summary["requires_python"])
        self.assertEqual(summary["dependencies"], [])


class TestEx06Options(unittest.TestCase):
    def setUp(self) -> None:
        # 由测试负责清理临时目录，便于在示例退出后独立检查归档。
        root = Path(self.enterContext(TemporaryDirectory()))
        with (
            patch.object(
                ex06_options, "TemporaryDirectory", return_value=nullcontext(root)
            ),
            redirect_stdout(StringIO()),
        ):
            ex06_options.main()
        path = root / "reportkit-1.0-py3-none-any.whl"
        self.archive = self.enterContext(ZipFile(path))

    def test_member_compression(self) -> None:
        expected = {
            "reportkit/__init__.py": ZIP_DEFLATED,
            "reportkit/data/sample.csv.gz": ZIP_STORED,
            "reportkit-1.0.data/scripts/reportkit": ZIP_DEFLATED,
        }
        for name, method in expected.items():
            with self.subTest(name=name):
                self.assertEqual(self.archive.getinfo(name).compress_type, method)

    def test_gzip_csv_contents(self) -> None:
        data = self.archive.read("reportkit/data/sample.csv.gz")
        self.assertEqual(gzip.decompress(data), b"month,count\n01,12\n02,18\n")

    def test_executable_script(self) -> None:
        script = self.archive.getinfo("reportkit-1.0.data/scripts/reportkit")
        self.assertEqual(script.create_system, 3)
        self.assertEqual(script.external_attr >> 16, stat.S_IFREG | 0o755)
        self.assertEqual(
            self.archive.read(script), b"#!python\nfrom reportkit import main\nmain()\n"
        )


if __name__ == "__main__":
    unittest.main()
