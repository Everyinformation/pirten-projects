"""运行本地 rfc3986 核心 API 测试：python3 -I -B -S test_local.py -v"""

import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
sys.path[:0] = [str(SRC), str(ROOT)]

import rfc3986
from examples_local import ex06_options
from examples_local.ex05_compose import page_link
from rfc3986 import exceptions, uri_reference
from rfc3986.builder import URIBuilder
from rfc3986.validators import Validator


def setUpModule():
    if Path(rfc3986.__file__).resolve() != SRC / "rfc3986" / "__init__.py":
        raise ImportError("测试必须使用当前项目 src 目录中的 rfc3986")


class TestParsing(unittest.TestCase):
    def test_components_and_round_trip(self):
        uri = "https://example.org:8443/docs?lang=zh#intro"
        ref = uri_reference(uri)
        self.assertIsInstance(ref, rfc3986.URIReference)
        self.assertEqual(ref.scheme, "https")
        self.assertEqual(ref.authority, "example.org:8443")
        self.assertEqual(ref.host, "example.org")
        self.assertEqual(ref.port, "8443")
        self.assertEqual(ref.path, "/docs")
        self.assertEqual(ref.query, "lang=zh")
        self.assertEqual(ref.fragment, "intro")
        self.assertEqual(ref.unsplit(), uri)

    def test_utf8_bytes_and_percent_encoding(self):
        ref = uri_reference("/a b?q=雪".encode("utf-8"))
        self.assertEqual(ref.unsplit(), "/a%20b?q=%E9%9B%AA")

    def test_urlparse_returns_integer_port(self):
        uri = "https://example.org:8443/docs"
        result = rfc3986.urlparse(uri)
        self.assertIsInstance(result, rfc3986.ParseResult)
        self.assertEqual(result.hostname, "example.org")
        self.assertEqual(result.port, 8443)
        self.assertEqual(result.geturl(), uri)

    def test_iri_to_uri(self):
        iri = rfc3986.iri_reference("https://bücher.example/docs")
        self.assertIsInstance(iri, rfc3986.IRIReference)
        self.assertEqual(iri.host, "bücher.example")
        # 使用 Python 内置的 IDNA 编码器，无需安装可选依赖。
        ref = iri.encode(idna_encoder=lambda label: label.encode("idna"))
        self.assertEqual(ref.unsplit(), "https://xn--bcher-kva.example/docs")


class TestURIProcessing(unittest.TestCase):
    def test_normalize_uri(self):
        uri = "HTTPS://EXAMPLE.ORG/a/../Guide?q=%3a"
        expected = "https://example.org/Guide?q=%3A"
        self.assertEqual(rfc3986.normalize_uri(uri), expected)
        self.assertEqual(uri_reference(uri).normalize().unsplit(), expected)

    def test_copy_with_preserves_original(self):
        ref = uri_reference("https://example.org/docs#intro")
        changed = ref.copy_with(query="lang=zh", fragment=None)
        self.assertEqual(changed.unsplit(), "https://example.org/docs?lang=zh")
        self.assertEqual(ref.unsplit(), "https://example.org/docs#intro")

    def test_resolve_relative_path(self):
        base = "https://example.org/guide/start.html"
        ref = uri_reference("../install.html")
        self.assertFalse(ref.is_absolute())
        resolved = ref.resolve_with(base)
        self.assertTrue(resolved.is_absolute())
        self.assertEqual(resolved.unsplit(), "https://example.org/install.html")

    def test_fragment_inherits_path_and_query(self):
        base = "https://example.org/docs?lang=zh"
        resolved = uri_reference("#intro").resolve_with(base)
        self.assertEqual(resolved.unsplit(), base + "#intro")

    def test_build_uri_from_parts(self):
        ref = (
            URIBuilder()
            .add_scheme("HTTPS")
            .add_host("EXAMPLE.ORG")
            .add_path("search")
            .add_query_from({"q": "quick start"})
            .finalize()
        )
        self.assertEqual(ref.unsplit(), "https://example.org/search?q=quick+start")


class TestValidation(unittest.TestCase):
    def setUp(self):
        self.rules = (
            Validator()
            .require_presence_of("scheme", "host")
            .check_validity_of("host", "port")
            .allow_schemes("https")
            .allow_ports("443", "8443")
        )

    def test_optional_port(self):
        for uri in ("https://example.org/docs", "https://example.org:8443/docs"):
            with self.subTest(uri=uri):
                self.assertIsNone(self.rules.validate(uri_reference(uri)))

    def test_missing_scheme(self):
        with self.assertRaises(exceptions.MissingComponentError) as error:
            self.rules.validate(uri_reference("//example.org/docs"))
        self.assertEqual(error.exception.components, ["scheme"])

    def test_disallowed_scheme(self):
        with self.assertRaises(exceptions.UnpermittedComponentError) as error:
            self.rules.validate(uri_reference("http://example.org/docs"))
        self.assertEqual(error.exception.component_name, "scheme")

    def test_disallowed_port(self):
        with self.assertRaises(exceptions.UnpermittedComponentError) as error:
            self.rules.validate(uri_reference("https://example.org:8080/docs"))
        self.assertEqual(error.exception.component_name, "port")

    def test_out_of_range_port(self):
        with self.assertRaises(exceptions.InvalidComponentsError) as error:
            self.rules.validate(uri_reference("https://example.org:70000/docs"))
        self.assertEqual(error.exception.components, ["port"])

    def test_is_valid_uri_requires_scheme(self):
        # 兼容入口会调用已弃用的 is_valid()。
        with self.assertWarns(DeprecationWarning):
            self.assertTrue(
                rfc3986.is_valid_uri("https://example.org", require_scheme=True)
            )
            self.assertFalse(rfc3986.is_valid_uri("/docs", require_scheme=True))


class TestEdgeCases(unittest.TestCase):
    def test_empty_reference(self):
        for value in ("", b""):
            with self.subTest(value=value):
                ref = uri_reference(value)
                self.assertEqual(tuple(ref), (None, None, None, None, None))
                self.assertEqual(ref.unsplit(), "")
                self.assertFalse(ref.is_absolute())

    def test_explicit_empty_query_and_fragment(self):
        cases = [("?", "", None), ("#", None, ""), ("?#", "", "")]
        for uri, query, fragment in cases:
            with self.subTest(uri=uri):
                ref = uri_reference(uri)
                self.assertEqual((ref.query, ref.fragment), (query, fragment))
                self.assertEqual(ref.unsplit(), uri)

    def test_none_is_not_an_empty_reference(self):
        with self.assertRaises(TypeError):
            uri_reference(None)

    def test_invalid_utf8_bytes(self):
        with self.assertRaises(UnicodeDecodeError):
            uri_reference(b"/docs/\xff")

    def test_percent_encoding_boundaries(self):
        for path, expected in (("/100%", "/100%25"), ("/a%20b", "/a%20b")):
            with self.subTest(path=path):
                self.assertEqual(uri_reference(path).path, expected)

    def test_empty_reference_inherits_base_without_fragment(self):
        base = "https://example.org/docs?lang=zh#intro"
        resolved = uri_reference("").resolve_with(base)
        self.assertEqual(resolved.unsplit(), "https://example.org/docs?lang=zh")

    def test_relative_base_rejected(self):
        with self.assertRaises(exceptions.ResolutionError):
            uri_reference("next.html").resolve_with("/docs/start.html")

    def test_non_numeric_port(self):
        uri = "https://example.org:abc/docs"
        with self.assertRaises(exceptions.InvalidAuthority):
            uri_reference(uri).authority_info()
        with self.assertRaises(exceptions.InvalidPort):
            rfc3986.urlparse(uri)

    def test_port_limits_inclusive(self):
        rules = Validator().require_presence_of("port").check_validity_of("port")
        for port in (0, 65535):
            with self.subTest(port=port):
                ref = uri_reference(f"https://example.org:{port}/")
                self.assertEqual(ref.port, str(port))
                self.assertIsNone(rules.validate(ref))

    def test_builder_rejects_ports_outside_limits(self):
        for port in (-1, 65536):
            with self.subTest(port=port):
                with self.assertRaises(ValueError):
                    URIBuilder().add_port(port)


class TestErrorPaths(unittest.TestCase):
    def test_invalid_ipv4_authority(self):
        ref = uri_reference("https://256.0.0.1:443/docs")
        # 属性读取返回 None，显式拆分则抛出异常。
        self.assertIsNone(ref.host)
        self.assertIsNone(ref.port)
        with self.assertRaises(exceptions.InvalidAuthority):
            ref.authority_info()

    def test_strict_parse_rejects_unclosed_ipv6_literal(self):
        with self.assertRaises(exceptions.InvalidAuthority):
            rfc3986.ParseResult.from_string("https://[::1/docs", strict=True)

    def test_invalid_host_returns_false(self):
        with self.assertWarns(DeprecationWarning):
            self.assertIs(rfc3986.is_valid_uri("https://bad host/docs"), False)

    def test_validator_identifies_invalid_host(self):
        ref = uri_reference("https://[::1::2]/docs")
        with self.assertRaises(exceptions.InvalidComponentsError) as error:
            Validator().check_validity_of("host").validate(ref)
        self.assertEqual(error.exception.components, ["host"])
        self.assertIs(error.exception.uri, ref)

    def test_validator_reports_all_missing_components(self):
        rules = Validator().require_presence_of("scheme", "host", "path")
        with self.assertRaises(exceptions.MissingComponentError) as error:
            rules.validate(uri_reference("/docs"))
        self.assertCountEqual(error.exception.components, ["scheme", "host"])

    def test_validator_reports_disallowed_host(self):
        rules = Validator().allow_hosts("docs.example.org")
        with self.assertRaises(exceptions.UnpermittedComponentError) as error:
            rules.validate(uri_reference("https://other.example.org/docs"))
        self.assertEqual(error.exception.component_name, "host")
        self.assertEqual(error.exception.component_value, "other.example.org")
        self.assertEqual(error.exception.allowed_values, {"docs.example.org"})

    def test_forbidden_password_field_even_when_empty(self):
        ref = uri_reference("https://:@example.org/docs")
        with self.assertRaises(exceptions.PasswordForbidden) as error:
            Validator().forbid_use_of_password().validate(ref)
        self.assertIs(error.exception.uri, ref)

    def test_validator_rejects_unknown_component(self):
        rules = Validator()
        for configure in (rules.require_presence_of, rules.check_validity_of):
            with self.subTest(method=configure.__name__):
                with self.assertRaisesRegex(ValueError, "hostname"):
                    configure("hostname")

    def test_builder_rejects_non_numeric_port(self):
        with self.assertRaises(ValueError):
            URIBuilder().add_port("abc")


class TestEx05Compose(unittest.TestCase):
    def test_preserves_repeated_tags_blank_values_and_fragment(self):
        base = "https://docs.example.org/search"
        self.assertEqual(
            page_link(base + "?tag=python&lang=&tag=web&page=1#results", 2),
            base + "?tag=python&lang=&tag=web&page=2#results",
        )

    def test_replaces_all_existing_page_parameters(self):
        self.assertEqual(
            page_link("/search?page=1&q=guide&page=2", 3),
            "/search?q=guide&page=3",
        )

    def test_adds_query_before_fragment(self):
        self.assertEqual(
            page_link("/search#results", 4), "/search?page=4#results"
        )

    def test_distinguishes_encoded_plus_signs_from_spaces(self):
        self.assertEqual(
            page_link("/search?q=C%2B%2B%20guide", 2),
            "/search?q=C%2B%2B+guide&page=2",
        )


class TestEx06Options(unittest.TestCase):
    def test_lazy_normalization_default_and_override(self):
        url = "HTTPS://EXAMPLE.ORG/a/../Guide?q=%2f"
        parse = rfc3986.ParseResult.from_string
        self.assertEqual(parse(url).unsplit(), url)
        self.assertEqual(parse(url, lazy_normalize=True).unsplit(), url)
        self.assertEqual(
            parse(url, lazy_normalize=False).unsplit(),
            "https://example.org/Guide?q=%2F",
        )

    def test_same_scheme_resolution_default_and_override(self):
        base = "https://example.org/docs/start.html"
        ref = uri_reference("https:next.html")
        expected = "https://example.org/docs/next.html"
        self.assertEqual(ref.resolve_with(base).unsplit(), expected)
        self.assertEqual(
            ref.resolve_with(base, strict=False).unsplit(), expected
        )
        self.assertEqual(
            ref.resolve_with(base, strict=True).unsplit(), "https:next.html"
        )

    def test_example_reports_all_four_option_results(self):
        with redirect_stdout(StringIO()) as output:
            ex06_options.main()
        results = [
            line for line in output.getvalue().splitlines() if " -> " in line
        ]
        self.assertCountEqual(
            results,
            [
                "lazy_normalize=True -> "
                "HTTPS://DOCS.EXAMPLE.ORG/guide/./start.html?q=%2f",
                "lazy_normalize=False -> "
                "https://docs.example.org/guide/start.html?q=%2F",
                "strict=False -> https://docs.example.org/guide/next.html",
                "strict=True -> https:next.html",
            ],
        )


class TestEx07Unicode(unittest.TestCase):
    def test_idna_host_labels(self):
        cases = [
            ("例子.测试", "xn--fsqu00a.xn--0zwm56d"),
            ("docs.例子.测试", "docs.xn--fsqu00a.xn--0zwm56d"),
            ("example.org", "example.org"),
        ]
        for host, expected in cases:
            with self.subTest(host=host):
                iri = rfc3986.iri_reference(f"https://{host}:8443/docs")
                self.assertEqual(iri.host, host)
                uri = iri.encode(idna_encoder=lambda label: label.encode("idna"))
                self.assertEqual(uri.authority, f"{expected}:8443")

    def test_utf8_component_encoding(self):
        cases = [
            ("/搜索", "/%E6%90%9C%E7%B4%A2"),
            ("?q=雪&lang=zh", "?q=%E9%9B%AA&lang=zh"),
            ("#结果", "#%E7%BB%93%E6%9E%9C"),
            ("/a%20雪", "/a%20%E9%9B%AA"),
            ("/📚", "/%F0%9F%93%9A"),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                encoded = rfc3986.iri_reference(text).unsplit()
                self.assertEqual(encoded, expected)
                self.assertEqual(uri_reference(encoded).unsplit(), expected)

    def test_full_iri_from_text_and_bytes(self):
        text = "https://例子.测试/搜索?q=雪#结果"
        expected = (
            "https://xn--fsqu00a.xn--0zwm56d/%E6%90%9C%E7%B4%A2"
            "?q=%E9%9B%AA#%E7%BB%93%E6%9E%9C"
        )
        for value in (text, text.encode("utf-8")):
            with self.subTest(input_type=type(value).__name__):
                iri = rfc3986.iri_reference(value)
                uri = iri.encode(idna_encoder=lambda label: label.encode("idna"))
                self.assertEqual(uri.unsplit(), expected)


if __name__ == "__main__":
    unittest.main()
