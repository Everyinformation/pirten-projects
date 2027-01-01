import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from mdlinks import audit_file, audit_markdown, audit_path, main


class MarkdownLinksTest(unittest.TestCase):
    def test_local_files_images_and_line_numbers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            document = root / "docs" / "guide.md"
            document.parent.mkdir()
            (document.parent / "present.md").write_text("ok", encoding="utf-8")
            (document.parent / "image.png").write_bytes(b"image")
            markdown = (
                "[present](present.md)\n"
                "![diagram](image.png)\n"
                "[missing](missing.md)\n"
            )
            document.write_text(markdown, encoding="utf-8")

            results = audit_file(document)

        self.assertEqual(
            results,
            [
                {
                    "source_file": str(document),
                    "line_number": 1,
                    "link_text": "present",
                    "target": "present.md",
                    "status": "ok",
                },
                {
                    "source_file": str(document),
                    "line_number": 2,
                    "link_text": "diagram",
                    "target": "image.png",
                    "status": "ok",
                },
                {
                    "source_file": str(document),
                    "line_number": 3,
                    "link_text": "missing",
                    "target": "missing.md",
                    "status": "broken",
                },
            ],
        )

    def test_external_schemes_are_external(self):
        markdown = (
            "[web](https://example.test/page) [secure](HTTP://example.test) "
            "[mail](mailto:user@example.test) [phone](tel:+15551212) "
            "[file-transfer](ftp://example.test/file)"
        )

        results = audit_markdown(markdown, "notes/readme.md")

        self.assertEqual([result["status"] for result in results], ["external"] * 5)

    def test_anchors_and_file_anchors(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            document = root / "index.md"
            target = root / "other.md"
            target.write_text("# Details\n", encoding="utf-8")
            markdown = (
                "# Intro\n"
                "[same section](#intro)\n"
                "[other section](other.md#details)\n"
                "[missing file](absent.md#details)\n"
                "[missing anchor](other.md#missing)"
            )
            results = audit_markdown(markdown, document)

        self.assertEqual(
            [result["status"] for result in results], ["ok", "ok", "broken", "broken"]
        )
        self.assertEqual(results[1]["target"], "other.md#details")
        self.assertEqual(results[2]["reason"], "target file does not exist")
        self.assertIn("anchor 'missing' not found", results[3]["reason"])

    def test_github_slugs_support_unicode_punctuation_and_duplicates(self):
        markdown = (
            "# 中文标题！\n"
            "# C++ Guide\n"
            "# 重复 标题\n"
            "# 重复 标题\n"
            "[中文](#中文标题) [punctuation](#c-guide)\n"
            "[duplicate](#重复-标题-1)"
        )

        results = audit_markdown(markdown)

        self.assertEqual([result["status"] for result in results], ["ok"] * 3)

    def test_setext_heading_and_missing_anchor(self):
        markdown = (
            "Setext 标题\n"
            "=============\n"
            "[setext](#setext-标题)\n"
            "[missing](#does-not-exist)"
        )

        results = audit_markdown(markdown)

        self.assertEqual(results[0]["status"], "ok")
        self.assertEqual(results[1]["status"], "broken")
        self.assertEqual(results[1]["reason"], "anchor 'does-not-exist' not found")

    def test_fenced_code_is_not_a_heading(self):
        markdown = (
            "```markdown\n"
            "# Example in code\n"
            "```\n"
            "# Real heading\n"
            "[real](#real-heading)\n"
            "[code](#example-in-code)"
        )

        results = audit_markdown(markdown)

        self.assertEqual(results[0]["status"], "ok")
        self.assertEqual(results[1]["status"], "broken")

    def test_angle_bracket_destination_and_nested_parentheses(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            document = root / "index.md"
            target = root / "file (copy).md"
            target.write_text("target", encoding="utf-8")

            results = audit_markdown(
                "[copy](<file (copy).md>)", source_file=document
            )

        self.assertEqual(results[0]["target"], "file (copy).md")
        self.assertEqual(results[0]["status"], "ok")

    def test_reference_links_forms_case_and_undefined_labels(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "image.png").write_bytes(b"image")
            document = root / "references.md"
            document.write_text(
                "[Full][DEST]\n"
                "[Collapsed][]\n"
                "[Shortcut]\n"
                "![Picture][IMAGE]\n"
                "[missing]\n"
                "[other][missing]\n"
                "[dest]: https://example.test/full\n"
                "[collapsed]: https://example.test/collapsed\n"
                "[shortcut]: https://example.test/shortcut\n"
                "![image]: image.png\n",
                encoding="utf-8",
            )

            results = audit_file(document)

        self.assertEqual(len(results), 4)
        self.assertEqual(
            [(result["link_text"], result["target"], result["status"]) for result in results],
            [
                ("Full", "https://example.test/full", "external"),
                ("Collapsed", "https://example.test/collapsed", "external"),
                ("Shortcut", "https://example.test/shortcut", "external"),
                ("Picture", "image.png", "ok"),
            ],
        )

    def test_reference_links_inside_fenced_code_are_ignored(self):
        markdown = (
            "```markdown\n"
            "[inside]\n"
            "```\n"
            "[outside]\n"
            "[outside]: https://example.test\n"
        )

        results = audit_markdown(markdown)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["line_number"], 4)

    def test_audit_path_recurses_skips_directories_excludes_and_counts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "target.md").write_text("# Target\n", encoding="utf-8")
            (root / "index.md").write_text(
                "[ok](target.md) [external](https://example.test) [bad](missing.md)",
                encoding="utf-8",
            )
            nested = root / "nested"
            nested.mkdir()
            (nested / "guide.markdown").write_text(
                "[parent](../target.md)", encoding="utf-8"
            )
            (root / "excluded.md").write_text(
                "[excluded](missing.md)", encoding="utf-8"
            )
            for skipped in (root / ".hidden", root / "node_modules", root / ".git"):
                skipped.mkdir()
                (skipped / "ignored.md").write_text(
                    "[ignored](missing.md)", encoding="utf-8"
                )
            (root / "notes.txt").write_text(
                "[not scanned](missing.md)", encoding="utf-8"
            )

            summary = audit_path(root, exclude="excluded*.md")

        self.assertEqual(summary["counts"], {"ok": 2, "broken": 1, "external": 1})
        self.assertEqual(len(summary["results"]), 4)
        self.assertEqual(
            {Path(result["source_file"]).name for result in summary["results"]},
            {"index.md", "guide.markdown"},
        )

    def test_cli_text_output_multiple_paths_and_broken_exit_code(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            good = root / "good.md"
            bad = root / "bad.md"
            good.write_text("[external](https://example.test)\n", encoding="utf-8")
            bad.write_text("[missing](missing.md)\n", encoding="utf-8")
            output = StringIO()

            with redirect_stdout(output):
                code = main([str(good), str(bad)])

        self.assertEqual(code, 1)
        self.assertEqual(
            output.getvalue().splitlines(),
            [
                f"{good}:1 [external] https://example.test",
                f"{bad}:1 [broken] missing.md (target file does not exist)",
            ],
        )

    def test_cli_json_only_broken_and_quiet(self):
        with tempfile.TemporaryDirectory() as directory:
            document = Path(directory) / "links.md"
            document.write_text(
                "[good](https://example.test)\n[bad](missing.md)\n",
                encoding="utf-8",
            )

            json_output = StringIO()
            with redirect_stdout(json_output):
                code = main(["--json", "--only-broken", str(document)])
            payload = json.loads(json_output.getvalue())

            quiet_output = StringIO()
            with redirect_stdout(quiet_output):
                quiet_code = main(["--quiet", str(document)])

        self.assertEqual(code, 1)
        self.assertEqual(quiet_code, 1)
        self.assertEqual(payload["counts"], {"ok": 0, "broken": 1, "external": 1})
        self.assertEqual(len(payload["results"]), 1)
        self.assertEqual(payload["results"][0]["status"], "broken")
        self.assertEqual(quiet_output.getvalue().strip(), "ok=0 broken=1 external=1")

    def test_cli_repeated_exclude_and_success_exit_code(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "good.md").write_text(
                "[good](https://example.test)\n", encoding="utf-8"
            )
            (root / "skip.md").write_text(
                "[bad](missing.md)\n", encoding="utf-8"
            )
            nested = root / "nested"
            nested.mkdir()
            (nested / "skip.markdown").write_text(
                "[bad](missing.md)\n", encoding="utf-8"
            )
            output = StringIO()
            with redirect_stdout(output):
                code = main(
                    [
                        "--quiet",
                        "--exclude",
                        "skip.md",
                        "--exclude",
                        "nested/**",
                        str(root),
                    ]
                )

        self.assertEqual(code, 0)
        self.assertEqual(output.getvalue().strip(), "ok=0 broken=0 external=1")

    def test_cli_module_and_script_entrypoints_and_invalid_path(self):
        with tempfile.TemporaryDirectory() as directory:
            document = Path(directory) / "good.md"
            document.write_text("[good](https://example.test)\n", encoding="utf-8")
            environment = {"PYTHONDONTWRITEBYTECODE": "1"}
            module_run = subprocess.run(
                [sys.executable, "-m", "mdlinks", "--quiet", str(document)],
                cwd=Path(__file__).parent,
                env={**os.environ, **environment},
                capture_output=True,
                text=True,
                check=False,
            )
            script_run = subprocess.run(
                [sys.executable, str(Path(__file__).parent / "mdlinks.py"), "--quiet", str(document)],
                cwd=Path(__file__).parent,
                env={**os.environ, **environment},
                capture_output=True,
                text=True,
                check=False,
            )

            error_output = StringIO()
            with redirect_stderr(error_output):
                invalid_code = main([str(Path(directory) / "does-not-exist.md")])

        self.assertEqual(module_run.returncode, 0)
        self.assertEqual(module_run.stdout.strip(), "ok=0 broken=0 external=1")
        self.assertEqual(script_run.returncode, 0)
        self.assertEqual(script_run.stdout.strip(), "ok=0 broken=0 external=1")
        self.assertEqual(invalid_code, 2)
        self.assertIn("path does not exist", error_output.getvalue())

    def test_link_titles_and_angle_bracket_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "b.md").write_text("target", encoding="utf-8")
            (root / "b c.md").write_text("target", encoding="utf-8")
            source = root / "source.md"
            results = audit_markdown(
                '[title](b.md "a title") [spaces](<b c.md>)', source
            )

        self.assertEqual([result["status"] for result in results], ["ok", "ok"])
        self.assertEqual([result["target"] for result in results], ["b.md", "b c.md"])

    def test_url_encoded_and_unicode_file_names(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "space name.md").write_text("space", encoding="utf-8")
            (root / "中文文件.md").write_text("中文", encoding="utf-8")
            source = root / "source.md"
            results = audit_markdown(
                "[space](space%20name.md) [unicode](中文文件.md)", source
            )

        self.assertEqual([result["status"] for result in results], ["ok", "ok"])

    def test_inline_code_and_escaped_brackets_are_not_links(self):
        markdown = (
            "`[code](missing.md)` [real](https://example.test) "
            r"\[escaped](missing.md) \![image](missing.png)"
        )

        results = audit_markdown(markdown)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["link_text"], "real")

    def test_nested_parentheses_and_empty_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            nested = root / "folder_(copy)"
            nested.mkdir()
            (nested / "file.md").write_text("target", encoding="utf-8")
            source = root / "source.md"
            results = audit_markdown(
                "[nested](folder_(copy)/file.md) "
                r"[escaped](folder_\(copy\)/file.md) []()",
                source,
            )

        self.assertEqual(results[0]["status"], "ok")
        self.assertEqual(results[0]["target"], "folder_(copy)/file.md")
        self.assertEqual(results[1]["status"], "ok")
        self.assertEqual(results[1]["target"], "folder_(copy)/file.md")
        self.assertEqual(results[2]["target"], "")
        self.assertEqual(results[2]["status"], "ok")

    def test_url_encoded_anchor(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.md"
            markdown = "# 中文 标题\n[encoded](#中文%20标题)"

            results = audit_markdown(markdown, source)

        self.assertEqual(results[0]["status"], "ok")

    def test_directory_absolute_tilde_and_windows_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target_directory = root / "assets"
            target_directory.mkdir()
            absolute_file = root / "absolute.md"
            absolute_file.write_text("target", encoding="utf-8")
            source = root / "source.md"
            markdown = (
                f"[directory]({target_directory}) "
                f"[absolute]({absolute_file}) [home](~) "
                r"[windows](C:\\missing\\file.md)"
            )

            results = audit_markdown(markdown, source)

        self.assertEqual([result["status"] for result in results[:3]], ["ok"] * 3)
        self.assertEqual(results[3]["status"], "broken")

    def test_symlink_and_binary_target_do_not_crash(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            real_file = root / "real.md"
            real_file.write_text("target", encoding="utf-8")
            symlink = root / "alias.md"
            try:
                symlink.symlink_to(real_file)
            except (OSError, NotImplementedError):
                self.skipTest("symbolic links are unavailable")
            broken_symlink = root / "broken-link.md"
            broken_symlink.symlink_to(root / "missing.md")
            binary = root / "binary.md"
            binary.write_bytes(b"\xff\xfe\x00\x01")
            source = root / "source.md"
            results = audit_markdown(
                "[link](alias.md) [broken](broken-link.md) "
                "[binary](binary.md#heading)",
                source,
            )

        self.assertEqual(results[0]["status"], "ok")
        self.assertEqual(results[1]["status"], "broken")
        self.assertEqual(results[2]["status"], "broken")
        self.assertIn("could not be read", results[2]["reason"])

    def test_unreadable_target_document_does_not_crash(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target.md"
            target.write_text("# Heading\n", encoding="utf-8")
            source = root / "source.md"

            original_read_text = Path.read_text

            def read_text_with_permission_error(path, *args, **kwargs):
                if path == target:
                    raise PermissionError("permission denied")
                return original_read_text(path, *args, **kwargs)

            with patch.object(Path, "read_text", read_text_with_permission_error):
                results = audit_markdown("[target](target.md#heading)", source)

        self.assertEqual(results[0]["status"], "broken")
        self.assertEqual(results[0]["reason"], "target document could not be read")

    def test_binary_source_file_is_skipped_without_crashing(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / "binary.md"
            binary.write_bytes(b"\xff\xfe\x00\x01")

            results = audit_file(binary)

        self.assertEqual(results, [])

    def test_large_document_with_5000_links_completes_quickly(self):
        markdown = "\n".join(
            f"[link {index}](https://example.test/{index})" for index in range(5000)
        )

        started = time.perf_counter()
        results = audit_markdown(markdown)
        elapsed = time.perf_counter() - started

        self.assertEqual(len(results), 5000)
        self.assertLess(elapsed, 5.0, f"audit took {elapsed:.3f}s")


if __name__ == "__main__":
    unittest.main()
