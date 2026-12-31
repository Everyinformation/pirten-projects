"""Small local unittest coverage for the learning examples."""

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from zipfile import ZipFile


# Ensure the tests exercise the source tree in this checkout.
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from distlib.database import get_required_dists, make_dist, make_graph
from distlib import DistlibException
from distlib.manifest import Manifest
from distlib.markers import interpret
from distlib.metadata import Metadata, MetadataInvalidError, MetadataMissingError
from distlib.util import (get_export_entry, iglob, normalize_name,
                          parse_requirement, path_to_cache_dir, zip_dir)
from distlib.version import (NormalizedMatcher, NormalizedVersion,
                             UnsupportedVersionError, get_scheme)
from distlib.wheel import Wheel


def make_release(name, version, requirements=()):
    run_requires = []
    if requirements:
        run_requires.append({"requires": list(requirements)})
    return make_dist(
        name,
        version,
        summary="Test distribution",
        mapping={
            "metadata_version": "2.0",
            "name": name,
            "version": version,
            "summary": "Test distribution",
            "run_requires": run_requires,
        },
    )


class DistlibLocalTests(unittest.TestCase):

    def test_basic_requirement_and_version(self):
        requirement = parse_requirement("Demo_Pkg>=1.0")
        self.assertEqual(requirement.name, "Demo_Pkg")
        self.assertEqual(normalize_name(requirement.name), "demo-pkg")

        matcher = NormalizedMatcher(requirement.requirement)
        self.assertTrue(matcher.match("1.2.3"))
        self.assertFalse(matcher.match("0.9"))

    def test_metadata_extras_and_environment(self):
        metadata = Metadata(
            mapping={
                "metadata_version": "2.0",
                "name": "demo-package",
                "version": "1.2.3",
                "summary": "A test package",
                "run_requires": [
                    {"requires": ["core-lib>=1"]},
                    {
                        "requires": ["modern-lib"],
                        "environment": "python_version >= '3.8'",
                    },
                    {"requires": ["feature-lib"], "extra": "feature"},
                ],
            }
        )
        metadata.validate()
        self.assertEqual(metadata.name_and_version, "demo-package-1.2.3")
        self.assertEqual(
            metadata.get_requirements(
                metadata.run_requires,
                extras=["feature"],
                env={"python_version": "3.7"},
            ),
            ["core-lib>=1", "feature-lib"],
        )
        self.assertFalse(
            interpret("python_version >= '3.8'", {"python_version": "3.7"})
        )

    def test_dependency_graph_and_install_order(self):
        releases = [
            make_release("demo-app", "2.0", ("core-lib>=1", "plugin-lib>=2")),
            make_release("plugin-lib", "2.1", ("core-lib>=1",)),
            make_release("core-lib", "1.4"),
        ]
        graph = make_graph(releases)
        install_order, cycles = graph.topological_sort()
        self.assertEqual(
            [dist.name for dist in install_order],
            ["core-lib", "plugin-lib", "demo-app"],
        )
        self.assertEqual(cycles, [])
        self.assertEqual(graph.missing, {})
        app = releases[0]
        required = sorted(get_required_dists(releases, app), key=lambda dist: dist.name)
        self.assertEqual([dist.name for dist in required], ["core-lib", "plugin-lib"])

    def test_invalid_inputs_raise_expected_errors(self):
        self.assertIsNone(parse_requirement(""))
        self.assertIsNone(parse_requirement("# comment"))
        with self.assertRaises(SyntaxError):
            parse_requirement("bad requirement ???")
        with self.assertRaises(UnsupportedVersionError):
            NormalizedVersion("1..2")
        with self.assertRaises(SyntaxError):
            interpret("python_version >=", {"python_version": "3.11"})

    def test_boundary_values_and_dependency_failures(self):
        self.assertEqual(normalize_name(""), "")
        bare_requirement = parse_requirement("pkg")
        self.assertEqual(bare_requirement.name, "pkg")
        self.assertIsNone(bare_requirement.constraints)
        with self.assertRaises(AttributeError):
            parse_requirement(None)

        self.assertEqual(str(NormalizedVersion("0")), "0")
        self.assertTrue(
            NormalizedMatcher("pkg").match("999999999999999999999.0")
        )
        with self.assertRaises(ValueError):
            get_scheme("unknown")
        with self.assertRaises(MetadataMissingError):
            Metadata().validate()

        missing_graph = make_graph([
            make_release("needs-missing", "1.0", ("missing-lib>=1",))
        ])
        missing = list(missing_graph.missing.values())
        self.assertEqual(missing, [["missing-lib>=1"]])

        cycle_graph = make_graph([
            make_release("cycle-a", "1.0", ("cycle-b",)),
            make_release("cycle-b", "1.0", ("cycle-a",)),
        ])
        _, cycles = cycle_graph.topological_sort()
        self.assertEqual(
            sorted(dist.name for dist in cycles), ["cycle-a", "cycle-b"]
        )

    def test_error_paths_for_invalid_api_inputs(self):
        with self.assertRaises(SyntaxError):
            parse_requirement("pkg>>>1")
        with self.assertRaises(SyntaxError):
            NormalizedMatcher("pkg>>1")
        with self.assertRaises(MetadataInvalidError):
            Metadata(
                mapping={
                    "metadata_version": "2.0",
                    "name": "",
                    "version": "1.0",
                    "summary": "Invalid name",
                }
            )
        with self.assertRaises(DistlibException):
            Wheel("invalid.whl")

        self.assertIsNone(get_export_entry("not an entry"))
        with self.assertRaises(DistlibException):
            get_export_entry("entry[bad")

    def test_compose_files_hashes_json_and_zip_archive(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory) / "project"
            package = root / "pkg"
            package.mkdir(parents=True)
            (root / "README.txt").write_text(
                "local example\n", encoding="utf-8"
            )
            (package / "__init__.py").write_text(
                "VALUE = 42\n", encoding="utf-8"
            )
            (package / "data.json").write_text(
                '{"kind": "example"}\n', encoding="utf-8"
            )

            paths = sorted(
                Path(path)
                for path in iglob(str(root / "**"))
                if Path(path).is_file()
            )
            files = [
                (
                    path.relative_to(root).as_posix(),
                    hashlib.sha256(path.read_bytes()).hexdigest()[:12],
                )
                for path in paths
            ]
            self.assertEqual(
                files,
                [
                    ("README.txt", "c6919caefe9c"),
                    ("pkg/__init__.py", "09cbf5ae13a6"),
                    ("pkg/data.json", "60fd7c2725a5"),
                ],
            )

            data = json.loads(
                (package / "data.json").read_text(encoding="utf-8")
            )
            self.assertEqual(data["kind"], "example")

            archive = zip_dir(str(root))
            archive.seek(0)
            with ZipFile(archive) as zip_file:
                self.assertEqual(
                    sorted(zip_file.namelist()),
                    ["README.txt", "pkg/__init__.py", "pkg/data.json"],
                )
            self.assertEqual(normalize_name("Demo_Project"), "demo-project")

    def test_manifest_directives_glob_and_relative_cache_option(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory) / "source"
            (root / "src" / "nested").mkdir(parents=True)
            (root / "docs").mkdir()
            (root / "src" / "a.py").write_text("A = 1\n", encoding="utf-8")
            (root / "src" / "nested" / "b.py").write_text(
                "B = 2\n", encoding="utf-8"
            )
            (root / "docs" / "guide.txt").write_text(
                "Guide\n", encoding="utf-8"
            )
            (root / "top.txt").write_text("Top\n", encoding="utf-8")

            manifest = Manifest(base=str(root))
            manifest.findall()
            manifest.process_directive("recursive-include src *.py")
            manifest.process_directive("global-include *.txt")
            manifest.process_directive("prune src/nested")

            relative = lambda paths: sorted(
                Path(path).relative_to(root).as_posix() for path in paths
            )
            self.assertEqual(
                relative(manifest.files),
                ["docs/guide.txt", "src/a.py", "top.txt"],
            )
            self.assertEqual(
                relative(manifest.sorted(wantdirs=True)),
                [".", "docs", "docs/guide.txt", "src", "src/a.py", "top.txt"],
            )
            self.assertEqual(
                relative(iglob(str(root / "{top.txt,docs/guide.txt}"))),
                ["docs/guide.txt", "top.txt"],
            )
            self.assertEqual(
                path_to_cache_dir("build/output", use_abspath=False),
                "build--output.cache",
            )


if __name__ == "__main__":
    unittest.main()
