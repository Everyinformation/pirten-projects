"""离线测试当前项目中的 certifi 公开 API。"""

import json
import ssl
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import certifi

if Path(certifi.__file__).resolve() != ROOT / "certifi" / "__init__.py":
    raise ImportError("测试必须使用当前项目中的 certifi")

# 示例在导入时会修改 sys.path，将这些修改限制在导入期间。
with patch.object(sys, "path", sys.path.copy()):
    from examples_local import ex05_compose, ex06_options


class TestCertifi(unittest.TestCase):
    def test_public_api_exports(self):
        for name in ("where", "contents"):
            with self.subTest(name=name):
                self.assertIn(name, certifi.__all__)
                self.assertTrue(callable(getattr(certifi, name)))

    def test_where_points_to_local_bundle(self):
        path = certifi.where()
        self.assertIsInstance(path, str)
        self.assertTrue(Path(path).is_file())
        self.assertEqual(Path(path).resolve(), ROOT / "certifi" / "cacert.pem")

    def test_where_returns_stable_path(self):
        first = certifi.where()
        self.assertEqual(certifi.where(), first)

    def test_contents_is_pem_text(self):
        pem = certifi.contents()
        self.assertIsInstance(pem, str)
        self.assertTrue(pem.isascii())
        count = pem.count("-----BEGIN CERTIFICATE-----")
        self.assertGreater(count, 0)
        self.assertEqual(pem.count("-----END CERTIFICATE-----"), count)

    def test_contents_matches_file(self):
        expected = Path(certifi.where()).read_text(encoding="ascii")
        self.assertEqual(certifi.contents(), expected)

    def test_rejects_extra_positional_arguments(self):
        # 空字符串和 None 仍然各算一个参数。
        for func in (certifi.where, certifi.contents):
            for value in ("", None, sys.maxsize):
                with self.subTest(api=func.__name__, value=value):
                    with self.assertRaises(TypeError):
                        func(value)

    def test_rejects_unsupported_keywords(self):
        with self.assertRaises(TypeError):
            certifi.where(path=None)
        with self.assertRaises(TypeError):
            certifi.contents(encoding="")

    def test_cli_rejects_invalid_arguments(self):
        for arg in ("--unknown", "extra.pem", "--contents=yes"):
            with self.subTest(arg=arg):
                result = subprocess.run(
                    [sys.executable, "-B", "-E", "-S", "-m", "certifi", arg],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, "")
                # argparse 可能分别报告选项名和误传的值。
                for part in arg.split("="):
                    self.assertIn(part, result.stderr)

    def test_tls_loads_same_cas_from_path_and_text(self):
        by_file = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        by_file.load_verify_locations(cafile=certifi.where())
        by_text = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        by_text.load_verify_locations(cadata=certifi.contents())

        cas = set(by_file.get_ca_certs(binary_form=True))
        self.assertTrue(cas)
        self.assertEqual(cas, set(by_text.get_ca_certs(binary_form=True)))

    def test_bundle_path_variants(self):
        paths = (
            "certs/roots.pem",
            "shared certs/root bundle.pem",
            "证书目录/受信任的根证书.pem",
            "café/racines.pem",
            "certs#1/roots(2).pem",
        )
        data = Path(certifi.where()).read_bytes()
        reference = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        reference.load_verify_locations(cadata=certifi.contents())
        expected = set(reference.get_ca_certs(binary_form=True))
        self.assertTrue(expected)

        with tempfile.TemporaryDirectory() as tmp:
            for path in paths:
                with self.subTest(path=path):
                    bundle = Path(tmp) / path
                    bundle.parent.mkdir(parents=True, exist_ok=True)
                    bundle.write_bytes(data)
                    # 为每个路径单独加载，避免沿用上一用例的证书。
                    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
                    context.load_verify_locations(cafile=bundle)
                    self.assertEqual(set(context.get_ca_certs(binary_form=True)), expected)


class TestBundleEdges(unittest.TestCase):
    def setUp(self):
        # 只替换资源查找位置，保留真实的文件读取和 ASCII 解码行为。
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.bundle = Path(directory.name) / "cacert.pem"
        if hasattr(certifi.core, "files"):
            resource = patch.object(certifi.core, "files", return_value=self.bundle.parent)
        else:
            # Python 3.11 之前使用 importlib.resources.read_text。
            def read_text(package, name, encoding):
                return (self.bundle.parent / name).read_text(encoding=encoding)

            resource = patch.object(certifi.core, "read_text", read_text)
        resource.start()
        self.addCleanup(resource.stop)

    def test_contents_of_empty_bundle(self):
        self.bundle.write_bytes(b"")
        self.assertEqual(certifi.contents(), "")

    def test_contents_line_endings(self):
        # 直接写入字节，避免写文件时系统提前转换换行符。
        cases = (
            ("LF", b"# A\n# B\n", "# A\n# B\n"),
            ("CRLF", b"# A\r\n# B\r\n", "# A\n# B\n"),
            ("CR", b"# A\r# B\r", "# A\n# B\n"),
            ("mixed", b"# A\r\n# B\r# C\n", "# A\n# B\n# C\n"),
            ("blank line", b"# A\r\n\r\n# B\n", "# A\n\n# B\n"),
            ("no final newline", b"# A\r\n# B", "# A\n# B"),
        )
        for name, raw, expected in cases:
            with self.subTest(case=name):
                self.bundle.write_bytes(raw)
                self.assertEqual(certifi.contents(), expected)

    def test_contents_of_missing_bundle(self):
        with self.assertRaises(FileNotFoundError):
            certifi.contents()

    def test_contents_of_non_ascii_bundle(self):
        self.bundle.write_bytes(b"# \xc3\xa9\n")
        with self.assertRaises(UnicodeDecodeError):
            certifi.contents()

    def test_contents_rejects_directory_as_bundle(self):
        self.bundle.mkdir()
        with self.assertRaises((IsADirectoryError, PermissionError)):
            certifi.contents()

    def test_contents_preserves_truncated_pem(self):
        truncated = "-----BEGIN CERTIFICATE-----\n"
        self.bundle.write_text(truncated, encoding="ascii")
        self.assertEqual(certifi.contents(), truncated)

    def test_malformed_pem_is_returned_but_rejected_by_tls(self):
        # contents() 负责读取文本，证书格式由 TLS 客户端校验。
        invalid_pem = "not a PEM certificate"
        self.bundle.write_text(invalid_pem, encoding="ascii")
        text = certifi.contents()
        self.assertEqual(text, invalid_pem)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        with self.assertRaises(ssl.SSLError):
            context.load_verify_locations(cadata=text)

    def test_where_propagates_permission_error(self):
        core = certifi.core
        helper = "as_file" if hasattr(core, "as_file") else "get_path"
        # 模拟首次获取路径失败，不影响其他测试已缓存的路径。
        with patch.object(core, "_CACERT_PATH", None):
            with patch.object(core, helper, side_effect=PermissionError):
                with self.assertRaises(PermissionError):
                    certifi.where()


class TestEx05Compose(unittest.TestCase):
    def test_summary_matches_local_bundle(self):
        data = (ROOT / "certifi" / "cacert.pem").read_bytes()
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.load_verify_locations(cadata=data.decode("ascii"))
        summary = ex05_compose.bundle_summary()
        self.assertEqual(summary["certifi_version"], certifi.__version__)
        self.assertEqual(summary["bundle"], "cacert.pem")
        self.assertEqual(summary["size_bytes"], len(data))
        self.assertEqual(summary["pem_blocks"], data.count(b"-----END CERTIFICATE-----"))
        self.assertEqual(summary["loaded_ca"], len(context.get_ca_certs(binary_form=True)))

    def test_archive_preserves_manifest_and_bundle(self):
        summary = ex05_compose.bundle_summary()
        with ex05_compose.build_archive(summary) as buffer, ZipFile(buffer) as archive:
            self.assertCountEqual(archive.namelist(), ["manifest.json", "cacert.pem"])
            self.assertEqual(json.loads(archive.read("manifest.json")), summary)
            self.assertEqual(archive.read("cacert.pem"), Path(certifi.where()).read_bytes())

    def test_archive_uses_bundle_name_from_manifest(self):
        summary = ex05_compose.bundle_summary()
        summary["bundle"] = "roots.pem"
        with ex05_compose.build_archive(summary) as buffer, ZipFile(buffer) as archive:
            manifest = json.loads(archive.read("manifest.json"))
            self.assertEqual(manifest["bundle"], "roots.pem")
            self.assertNotIn("cacert.pem", archive.namelist())
            self.assertEqual(
                archive.read(manifest["bundle"]), Path(certifi.where()).read_bytes()
            )


class TestEx06Options(unittest.TestCase):
    def test_default_output_is_bundle_path(self):
        self.assertEqual(ex06_options.run_cli(), certifi.where() + "\n")

    def test_both_contents_options_print_full_pem(self):
        expected = certifi.contents() + "\n"
        for option in ("-c", "--contents"):
            with self.subTest(option=option):
                self.assertEqual(ex06_options.run_cli(option), expected)

    def test_combined_options_print_pem_once(self):
        expected = certifi.contents() + "\n"
        for options in (("-c", "--contents"), ("--contents", "-c")):
            with self.subTest(options=options):
                self.assertEqual(ex06_options.run_cli(*options), expected)


if __name__ == "__main__":
    unittest.main()
