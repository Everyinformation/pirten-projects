import errno
import hashlib
import io
import json
import os
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import call, patch

from dupfind import _sha256, find_duplicates, human_bytes, main, scan_files


class HashChunkTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.path = self.root / "data.bin"

    def test_large_file_digest_and_bounded_reads(self):
        block = bytes(range(256)) * 256
        expected = hashlib.sha256()
        with self.path.open("wb") as output:
            for _ in range(80):
                output.write(block)
                expected.update(block)
            output.write(b"tail!")
            expected.update(b"tail!")

        for options, limit in (({}, 1024**2), ({"chunk": 65536}, 65536)):
            with self.subTest(limit=limit), self.path.open("rb") as stream:
                sizes = []
                read = stream.read

                def bounded_read(size=-1):
                    self.assertEqual(size, limit)
                    data = read(size)
                    sizes.append(len(data))
                    return data

                with patch.object(Path, "open", return_value=stream), patch.object(
                    stream, "read", bounded_read
                ):
                    actual = _sha256(self.path, **options)
                self.assertEqual(actual, expected.digest())
                self.assertEqual(sizes, [limit] * (5 * 1024**2 // limit) + [5, 0])

    def test_chunk_boundaries(self):
        for size in (0, 1, 7, 8, 9, 16, 17):
            with self.subTest(size=size):
                data = bytes(range(size))
                self.path.write_bytes(data)
                self.assertEqual(_sha256(self.path, chunk=8), hashlib.sha256(data).digest())

    def test_find_duplicates_uses_chunk_and_checks_final_byte(self):
        copy = self.root / "other.bin"
        different = self.root / "different.bin"
        self.path.write_bytes(b"abcdef1")
        copy.write_bytes(b"abcdef1")
        different.write_bytes(b"abcdef2")

        with patch("dupfind._sha256", wraps=_sha256) as hash_file:
            groups = find_duplicates(self.root, chunk=3)
        self.assertEqual(groups, [[self.path, copy]])
        self.assertCountEqual(
            hash_file.call_args_list,
            [call(path, chunk=3) for path in (self.path, copy, different)],
        )

    def test_invalid_chunk_is_rejected_before_io(self):
        for chunk in (0, -1, None, 1.5, True):
            with self.subTest(chunk=chunk):
                with self.assertRaisesRegex(ValueError, "chunk"):
                    _sha256(self.path, chunk=chunk)
                with self.assertRaisesRegex(ValueError, "chunk"):
                    find_duplicates(self.root, chunk=chunk)


class HumanBytesTests(unittest.TestCase):
    def test_bytes_and_unit_boundaries(self):
        for size, expected in [
            (0, "0 B"),
            (1, "1 B"),
            (1023, "1023 B"),
            (1024, "1.00 KB"),
            (1024**2, "1.00 MB"),
            (1024**3, "1.00 GB"),
            (1024**4, "1024.00 GB"),
        ]:
            with self.subTest(size=size):
                self.assertEqual(human_bytes(size), expected)

    def test_fractional_units(self):
        self.assertEqual(human_bytes(1536), "1.50 KB")
        self.assertEqual(human_bytes(5 * 1024**2 // 4), "1.25 MB")
        self.assertEqual(human_bytes(1024**3 // 3 * 4), "1.33 GB")


class ScanFilesTests(unittest.TestCase):
    def test_nested_files_and_sizes(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            nested = root / "first" / "second"
            nested.mkdir(parents=True)
            (root / "empty").mkdir()
            (root / "top.txt").write_bytes(b"abc")
            (nested / "data.bin").write_bytes(b"\x00\xff")
            (nested / "zero.txt").touch()

            self.assertCountEqual(
                scan_files(root),
                [
                    (root / "top.txt", 3),
                    (nested / "data.bin", 2),
                    (nested / "zero.txt", 0),
                ],
            )

    def test_empty_directory(self):
        with TemporaryDirectory() as directory:
            self.assertEqual(scan_files(directory), [])


class SymlinkTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name)
        self.root = self.base / "scan"
        self.root.mkdir()

    def make_link(self, link, target, *, is_dir=False):
        try:
            link.symlink_to(target, target_is_directory=is_dir)
        except NotImplementedError as exc:
            self.skipTest(f"环境不支持符号链接：{exc}")
        except OSError as exc:
            if exc.errno in (errno.EPERM, errno.EACCES, errno.ENOSYS, errno.ENOTSUP):
                self.skipTest(f"环境不允许创建符号链接：{exc}")
            if getattr(exc, "winerror", None) == 1314:
                self.skipTest("当前用户没有创建符号链接的权限")
            raise

    def test_file_symlink(self):
        original = self.root / "original.txt"
        original.write_bytes(b"data")
        link = self.root / "alias.txt"
        self.make_link(link, original.name)

        self.assertEqual(scan_files(self.root), [(original, 4)])
        self.assertEqual(find_duplicates(self.root), [])
        self.assertCountEqual(
            scan_files(self.root, follow_symlinks=True), [(original, 4), (link, 4)]
        )
        groups = find_duplicates(self.root, follow_symlinks=True)
        self.assertEqual(len(groups), 1)
        self.assertCountEqual(groups[0], [original, link])

    def test_directory_symlink(self):
        outside = self.base / "outside"
        (outside / "nested").mkdir(parents=True)
        (outside / "nested" / "copy").write_bytes(b"data")
        original = self.root / "original"
        original.write_bytes(b"data")
        link = self.root / "linked"
        self.make_link(link, outside, is_dir=True)

        self.assertEqual(scan_files(self.root), [(original, 4)])
        self.assertEqual(find_duplicates(self.root), [])
        groups = find_duplicates(self.root, follow_symlinks=True)
        self.assertEqual(len(groups), 1)
        self.assertCountEqual(groups[0], [original, link / "nested" / "copy"])

    def test_symlink_as_scan_root(self):
        (self.root / "file").write_bytes(b"x")
        link = self.base / "alias"
        self.make_link(link, self.root, is_dir=True)

        self.assertEqual(scan_files(link), [])
        self.assertEqual(scan_files(link, follow_symlinks=True), [(link / "file", 1)])

    def test_broken_links_are_skipped_in_both_modes(self):
        self.make_link(self.root / "broken", self.base / "missing")
        self.make_link(self.root / "broken-dir", self.base / "missing-dir", is_dir=True)
        first = self.root / "first"
        second = self.root / "second"
        first.write_bytes(b"ok")
        second.write_bytes(b"ok")

        for follow in (False, True):
            with self.subTest(follow_symlinks=follow):
                self.assertCountEqual(
                    scan_files(self.root, follow_symlinks=follow), [(first, 2), (second, 2)]
                )
                groups = find_duplicates(self.root, follow_symlinks=follow)
                self.assertEqual(len(groups), 1)
                self.assertCountEqual(groups[0], [first, second])

    def test_directory_cycle_does_not_repeat_files(self):
        nested = self.root / "nested"
        nested.mkdir()
        file = nested / "file"
        file.write_bytes(b"x")
        self.make_link(nested / "back", self.root, is_dir=True)

        self.assertEqual(scan_files(self.root, follow_symlinks=True), [(file, 1)])

    def test_self_referencing_link_is_skipped(self):
        link = self.root / "loop"
        self.make_link(link, link)

        self.assertEqual(scan_files(self.root, follow_symlinks=True), [])


class FindDuplicatesTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def write_file(self, name, content):
        path = self.root / name
        path.write_bytes(content)
        return path

    def test_same_content_different_names(self):
        original = self.write_file("original.txt", b"same")
        copy = self.write_file("copy.bin", b"same")

        groups = find_duplicates(self.root)
        self.assertEqual(len(groups), 1)
        self.assertCountEqual(groups[0], [original, copy])

    def test_default_keep_uses_full_path_string_order(self):
        nested = self.root / "a"
        nested.mkdir()
        inside = self.write_file("a/copy.txt", b"same")
        first = self.write_file("a.txt", b"same")

        self.assertEqual(find_duplicates(self.root), [[first, inside]])

    def test_keep_by_modification_time(self):
        middle = self.write_file("a", b"same")
        newest = self.write_file("b", b"same")
        oldest = self.write_file("c", b"same")
        for index, path in enumerate((oldest, middle, newest)):
            timestamp = 1_700_000_000 + index * 10
            os.utime(path, (timestamp, timestamp))

        self.assertEqual(find_duplicates(self.root), [[middle, newest, oldest]])
        self.assertEqual(
            find_duplicates(self.root, keep="newest"), [[newest, middle, oldest]]
        )
        self.assertEqual(
            find_duplicates(self.root, keep="oldest"), [[oldest, middle, newest]]
        )

    def test_equal_mtimes_use_first_path_for_both_strategies(self):
        later = self.write_file("z", b"same")
        first = self.write_file("a", b"same")
        for path in (later, first):
            os.utime(path, (1_700_000_000, 1_700_000_000))

        for keep in ("newest", "oldest"):
            with self.subTest(keep=keep):
                self.assertEqual(find_duplicates(self.root, keep=keep), [[first, later]])

    def test_unknown_keep_strategy_is_invalid(self):
        with self.assertRaisesRegex(ValueError, "keep"):
            find_duplicates(self.root, keep="unknown")

    def test_same_size_different_content(self):
        self.write_file("a.bin", b"abc")
        self.write_file("b.bin", b"xyz")

        self.assertEqual(find_duplicates(self.root), [])

    def test_unique_sizes_skip_hashing(self):
        self.write_file("short.txt", b"a")
        self.write_file("long.txt", b"abcd")

        with patch("dupfind._sha256") as hash_file:
            self.assertEqual(find_duplicates(self.root), [])
            hash_file.assert_not_called()

    def test_separate_groups_and_unique_file_of_same_size(self):
        first = [self.write_file(name, b"ab") for name in ("a", "b")]
        second = [self.write_file(name, b"cd") for name in ("c", "d")]
        self.write_file("unique", b"ef")

        groups = find_duplicates(self.root)
        self.assertCountEqual(
            [sorted(group) for group in groups], [first, second]
        )

    def test_min_size_is_inclusive(self):
        self.write_file("small-a", b"a")
        self.write_file("small-b", b"a")
        exact = [self.write_file(name, b"ab") for name in ("a", "b")]
        larger = [self.write_file(name, b"abc") for name in ("c", "d")]

        groups = find_duplicates(self.root, min_size=2)
        self.assertCountEqual([sorted(group) for group in groups], [exact, larger])

    def test_default_ignores_empty_files_but_keeps_one_byte(self):
        self.write_file("empty-a", b"")
        self.write_file("empty-b", b"")
        one_byte = [self.write_file(name, b"x") for name in ("a", "b")]

        groups = find_duplicates(self.root)
        self.assertEqual(len(groups), 1)
        self.assertCountEqual(groups[0], one_byte)

    def test_include_empty_at_zero_min_size(self):
        empty = [self.write_file(name, b"") for name in ("a", "b")]

        self.assertEqual(find_duplicates(self.root, min_size=0), [])
        groups = find_duplicates(self.root, min_size=0, include_empty=True)
        self.assertEqual(len(groups), 1)
        self.assertCountEqual(groups[0], empty)

    def test_include_empty_respects_positive_min_size_before_hashing(self):
        self.write_file("a", b"")
        self.write_file("b", b"")

        with patch("dupfind._sha256") as hash_file:
            groups = find_duplicates(self.root, min_size=1, include_empty=True)
            self.assertEqual(groups, [])
            hash_file.assert_not_called()

    def test_negative_min_size_is_invalid(self):
        with self.assertRaises(ValueError):
            find_duplicates(self.root, min_size=-1)

    def test_include_exts_ignores_case_and_optional_dot(self):
        first = self.write_file("first.TXT", b"same")
        second = self.write_file("second.txt", b"same")
        self.write_file("other.bin", b"same")
        self.write_file("no_extension", b"same")
        self.write_file("backup.txt.bak", b"same")

        for exts in (["tXt"], [".TxT"], "TXT", ".txt"):
            with self.subTest(include_exts=exts):
                groups = find_duplicates(self.root, include_exts=exts)
                self.assertEqual(len(groups), 1)
                self.assertCountEqual(groups[0], [first, second])

    def test_multiple_extensions_can_share_a_duplicate_group(self):
        first = self.write_file("first.JpG", b"same")
        second = self.write_file("second.png", b"same")
        self.write_file("other.gif", b"same")

        groups = find_duplicates(self.root, include_exts={"jpg", ".PNG"})
        self.assertEqual(len(groups), 1)
        self.assertCountEqual(groups[0], [first, second])

    def test_extension_filter_runs_before_size_grouping(self):
        self.write_file("one.txt", b"same")
        self.write_file("two.bin", b"same")

        with patch("dupfind._sha256") as hash_file:
            self.assertEqual(find_duplicates(self.root, include_exts=["txt"]), [])
            hash_file.assert_not_called()

    def test_extension_filter_respects_min_size(self):
        self.write_file("small-a.txt", b"x")
        self.write_file("small-b.txt", b"x")
        first = self.write_file("a.txt", b"xy")
        second = self.write_file("b.TXT", b"xy")
        self.write_file("c.bin", b"xy")

        groups = find_duplicates(self.root, min_size=2, include_exts=["txt"])
        self.assertEqual(len(groups), 1)
        self.assertCountEqual(groups[0], [first, second])

    def test_empty_extension_list_matches_nothing(self):
        self.write_file("a.txt", b"same")
        self.write_file("b.txt", b"same")

        self.assertEqual(find_duplicates(self.root, include_exts=[]), [])


class ReadErrorTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.first = self.root / "a.txt"
        self.second = self.root / "b.txt"
        self.failed = self.root / "无法读取.txt"
        for path in (self.first, self.second, self.failed):
            path.write_bytes(b"same")

    def fail_open(self, failures):
        original = Path.open

        def open_file(path, *args, **kwargs):
            if path in failures:
                raise failures[path]
            return original(path, *args, **kwargs)

        return patch.object(Path, "open", open_file)

    def run_report(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main([str(self.root), *args])
        self.assertEqual(code, 0)
        return stdout.getvalue(), stderr.getvalue()

    def test_disappeared_after_scan_preserves_readable_pair(self):
        errors = []
        with self.fail_open({self.failed: FileNotFoundError("gone")}):
            groups = find_duplicates(self.root, errors=errors)
        self.assertEqual(groups, [[self.first, self.second]])
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0]["path"], str(self.failed))
        self.assertEqual(errors[0]["operation"], "read")
        self.assertIn("FileNotFoundError", errors[0]["error"])

    def test_multiple_open_failures_do_not_create_singleton_group(self):
        errors = []
        failures = {
            self.failed: PermissionError("denied"),
            self.first: FileNotFoundError("gone"),
        }
        with self.fail_open(failures):
            self.assertEqual(find_duplicates(self.root, errors=errors), [])
            self.assertEqual(find_duplicates(self.root), [])
            stdout, stderr = self.run_report()
        self.assertCountEqual(
            [item["path"] for item in errors], [str(self.failed), str(self.first)]
        )
        self.assertIn("在已检查的文件中未发现重复文件", stdout)
        self.assertIn("可回收空间总计 0 B", stdout)
        self.assertIn("2 个错误", stderr)
        for path in failures:
            self.assertIn(str(path), stderr)

    def test_io_error_after_partial_read_discards_digest(self):
        original = Path.open
        stream = io.BytesIO()
        errors = []

        def open_file(path, *args, **kwargs):
            if path == self.failed:
                return stream
            return original(path, *args, **kwargs)

        with patch.object(Path, "open", open_file), patch.object(
            stream, "read", side_effect=[b"same", OSError(errno.EIO, "read failed")]
        ):
            groups = find_duplicates(self.root, errors=errors)
        self.assertTrue(stream.closed)
        self.assertEqual(groups, [[self.first, self.second]])
        self.assertEqual(len(errors), 1)
        self.assertIn("read failed", errors[0]["error"])

    def test_scan_collects_stat_and_directory_errors(self):
        denied_dir = self.root / "blocked"
        denied_dir.mkdir()
        original_stat, original_iterdir = Path.stat, Path.iterdir

        def stat(path, *args, **kwargs):
            if path == self.failed:
                raise PermissionError("stat denied")
            return original_stat(path, *args, **kwargs)

        def iterdir(path):
            if path == denied_dir:
                raise PermissionError("directory denied")
            return original_iterdir(path)

        errors = []
        with patch.object(Path, "stat", stat), patch.object(Path, "iterdir", iterdir):
            files = scan_files(self.root, errors=errors)
            stdout, stderr = self.run_report("--json")
        self.assertCountEqual(files, [(self.first, 4), (self.second, 4)])
        self.assertCountEqual(
            [(item["path"], item["operation"]) for item in errors],
            [(str(self.failed), "stat"), (str(denied_dir), "iterdir")],
        )
        self.assertEqual(stderr, "")
        self.assertCountEqual(json.loads(stdout)["errors"], errors)

    def test_mtime_failure_excludes_missing_copy_from_suggestions(self):
        original_stat = Path.stat

        def stat(path, *args, **kwargs):
            if path == self.failed and kwargs.get("follow_symlinks", True):
                raise FileNotFoundError("gone after hashing")
            return original_stat(path, *args, **kwargs)

        for keep in ("oldest", "newest"):
            with self.subTest(keep=keep), patch.object(Path, "stat", stat):
                errors = []
                groups = find_duplicates(self.root, keep=keep, errors=errors)
                self.assertEqual(len(groups), 1)
                self.assertCountEqual(groups[0], [self.first, self.second])
                self.assertEqual(len(errors), 1)
                self.assertEqual(errors[0]["operation"], "mtime")

    def test_json_contains_errors_and_only_readable_paths(self):
        with self.fail_open({self.failed: PermissionError("denied")}):
            stdout, stderr = self.run_report("--json")
        self.assertEqual(stderr, "")
        report = json.loads(stdout)
        self.assertEqual(report["total_reclaimable"], 4)
        group, = report["groups"]
        self.assertEqual(group["paths"], [str(self.first), str(self.second)])
        error, = report["errors"]
        self.assertEqual(error["path"], str(self.failed))
        self.assertIn("PermissionError", error["error"])
        self.assertIn("denied", error["error"])

    def test_text_report_warns_about_incomplete_results_on_stderr(self):
        with self.fail_open({self.failed: PermissionError("denied")}):
            stdout, stderr = self.run_report()
        self.assertIn("可回收空间总计 4 B", stdout)
        self.assertNotIn(str(self.failed), stdout)
        self.assertIn(str(self.failed), stderr)
        self.assertIn("denied", stderr)
        self.assertNotIn("Traceback", stderr)

    def test_inaccessible_root_is_reported_as_an_error(self):
        original_stat = Path.stat

        def stat(path, *args, **kwargs):
            if path == self.root:
                raise PermissionError("root denied")
            return original_stat(path, *args, **kwargs)

        with patch.object(Path, "stat", stat):
            stdout, stderr = self.run_report("--json")
        self.assertEqual(stderr, "")
        report = json.loads(stdout)
        self.assertEqual(report["groups"], [])
        self.assertEqual(report["total_reclaimable"], 0)
        error, = report["errors"]
        self.assertEqual(error["path"], str(self.root))
        self.assertIn("root denied", error["error"])


class _CliTestCase(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / "sample files"
        self.root.mkdir()

    def run_cli(self, *args):
        script = Path(__file__).resolve().with_name("dupfind.py")
        return subprocess.run(
            [sys.executable, "-X", "utf8", script, *args],
            cwd=self.root.parent,
            capture_output=True,
            encoding="utf-8",
            timeout=10,
        )


@unittest.skipUnless(hasattr(os, "link"), "环境不支持硬链接")
class HardlinkTests(_CliTestCase):
    def make_link(self, original, link):
        try:
            link.hardlink_to(original)
        except NotImplementedError as exc:
            self.skipTest(f"环境不支持硬链接：{exc}")
        except OSError as exc:
            if exc.errno in (errno.EPERM, errno.EACCES, errno.ENOSYS, errno.ENOTSUP):
                self.skipTest(f"环境不允许创建硬链接：{exc}")
            if getattr(exc, "winerror", None) in (1, 50, 1314):
                self.skipTest(f"环境不允许创建硬链接：{exc}")
            raise

    def report(self, *args):
        result = self.run_cli(self.root, "--json", *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def test_linked_pair_is_marked_and_reclaims_nothing(self):
        first = self.root / "a.txt"
        first.write_bytes(b"data")
        nested = self.root / "nested"
        nested.mkdir()
        link = nested / "副本 1.txt"
        self.make_link(first, link)

        self.assertTrue(first.samefile(link))
        self.assertEqual(find_duplicates(self.root), [[first, link]])
        report = self.report()
        group, = report["groups"]
        paths = [str(first), str(link)]
        self.assertEqual(group["paths"], paths)
        self.assertEqual(group["hardlinks"], [{"paths": paths, "nlink": 2}])
        self.assertEqual(group["reclaimable"], 0)
        self.assertEqual(report["total_reclaimable"], 0)

        result = self.run_cli(self.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("建议保留", result.stdout)
        for path in paths:
            line, = [line for line in result.stdout.splitlines() if path in line]
            self.assertIn("硬链接组 1", line)
        self.assertIn("可回收空间总计 0 B", result.stdout)

    def test_independent_copy_counts_once_for_either_keep_choice(self):
        first, link, copy = [self.root / name for name in ("a", "b", "c")]
        first.write_bytes(b"same")
        self.make_link(first, link)
        copy.write_bytes(b"same")
        os.utime(first, (1_700_000_000, 1_700_000_000))
        os.utime(copy, (1_700_000_100, 1_700_000_100))

        for keep, expected in (("first", first), ("newest", copy)):
            with self.subTest(keep=keep):
                report = self.report("--keep", keep)
                group, = report["groups"]
                self.assertEqual(group["keep"], str(expected))
                self.assertEqual(group["hardlinks"][0]["paths"], [str(first), str(link)])
                self.assertEqual(group["reclaimable"], 4)
                self.assertEqual(report["total_reclaimable"], 4)

    def test_multiple_inodes_have_separate_link_sets(self):
        paths = [self.root / name for name in ("a", "b", "c", "d", "e")]
        for original in (paths[0], paths[1]):
            original.write_bytes(b"abc")
        self.make_link(paths[0], paths[2])
        self.make_link(paths[1], paths[3])
        self.make_link(paths[1], paths[4])

        report = self.report()
        group, = report["groups"]
        self.assertEqual(group["hardlinks"], [
            {"paths": [str(paths[0]), str(paths[2])], "nlink": 2},
            {"paths": [str(paths[1]), str(paths[3]), str(paths[4])], "nlink": 3},
        ])
        self.assertEqual(report["total_reclaimable"], 3)

    def test_link_outside_scan_prevents_reclaiming_its_inode(self):
        first, second = self.root / "a", self.root / "b"
        first.write_bytes(b"same")
        second.write_bytes(b"same")
        self.make_link(second, self.root.parent / "outside")

        report = self.report()
        group, = report["groups"]
        self.assertEqual(group["keep"], str(first))
        self.assertEqual(group["hardlinks"], [{"paths": [str(second)], "nlink": 2}])
        self.assertEqual(report["total_reclaimable"], 0)


class CliTests(_CliTestCase):
    def assert_empty_reports(self):
        text = self.run_cli(self.root)
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertEqual(text.stdout.splitlines(), ["未发现重复文件。", "可回收空间总计 0 B"])
        result = self.run_cli(self.root, "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            json.loads(result.stdout),
            {"groups": [], "total_reclaimable": 0, "total_reclaimable_human": "0 B"},
        )

    def test_empty_directory_end_to_end(self):
        self.assertEqual(scan_files(self.root), [])
        self.assertEqual(find_duplicates(self.root), [])
        self.assertEqual(find_duplicates(self.root, include_empty=True), [])
        self.assert_empty_reports()

    def test_only_empty_files_end_to_end(self):
        (self.root / "nested").mkdir()
        paths = [self.root / "a", self.root / "b", self.root / "nested" / "c"]
        for path in paths:
            path.touch()

        self.assertCountEqual(scan_files(self.root), [(path, 0) for path in paths])
        self.assertEqual(find_duplicates(self.root), [])
        self.assertEqual(find_duplicates(self.root, include_empty=True), [paths])
        self.assert_empty_reports()

    def test_deeply_nested_files_end_to_end(self):
        # 分段创建和清理 1024 层目录，避免临时目录清理自身超出递归限制。
        deepest = self.root
        for _ in range(4):
            section = TemporaryDirectory(dir=deepest)
            self.addCleanup(section.cleanup)
            deepest = Path(section.name)
            for _ in range(255):
                deepest /= "d"
                deepest.mkdir()

        first = self.root / "a.txt"
        copy = deepest / "copy.txt"
        for path in (first, copy):
            path.write_bytes(b"deep")

        self.assertCountEqual(scan_files(self.root), [(first, 4), (copy, 4)])
        self.assertEqual(find_duplicates(self.root), [[first, copy]])
        text = self.run_cli(self.root)
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertIn(f"重复副本  {copy}  (4 B)", text.stdout)
        result = self.run_cli(self.root, "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        group, = json.loads(result.stdout)["groups"]
        self.assertEqual(group["paths"], [str(first), str(copy)])
        self.assertEqual(group["reclaimable"], 4)

    def test_spaces_and_chinese_in_file_names(self):
        nested = self.root / "归档 目录"
        nested.mkdir()
        first = self.root / "原件  一.txt"
        copy = nested / "副本 二.txt"
        content = "测试".encode("utf-8")
        first.write_bytes(content)
        copy.write_bytes(content)

        self.assertCountEqual(scan_files(self.root), [(first, 6), (copy, 6)])
        self.assertEqual(find_duplicates(self.root), [[first, copy]])
        for encoding in ("utf-8", "ascii"):
            with self.subTest(encoding=encoding), patch.dict(
                os.environ, {"PYTHONIOENCODING": encoding}
            ):
                text = self.run_cli(self.root)
                self.assertEqual(text.returncode, 0, text.stderr)
                self.assertIn(f"建议保留  {first}  (6 B)", text.stdout)
                self.assertIn(f"重复副本  {copy}  (6 B)", text.stdout)

                result = self.run_cli(self.root, "--json")
                self.assertEqual(result.returncode, 0, result.stderr)
                group, = json.loads(result.stdout)["groups"]
                self.assertEqual(group["paths"], [str(first), str(copy)])
                self.assertEqual(group["keep"], str(first))
                self.assertEqual(group["duplicates"], [str(copy)])

    def test_duplicate_groups_show_paths_and_byte_sizes(self):
        nested = self.root / "nested"
        nested.mkdir()
        (self.root / "a.txt").write_bytes(b"abc")
        (nested / "copy.txt").write_bytes(b"abc")
        (self.root / "b.bin").write_bytes(b"xy")
        (self.root / "c.bin").write_bytes(b"xy")
        (self.root / "unique.txt").write_bytes(b"xyz")

        result = self.run_cli(self.root.name)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        base = Path(self.root.name)
        self.assertEqual(
            result.stdout.splitlines(),
            [
                "重复组 1（可回收 3 B）",
                f"  建议保留  {base / 'a.txt'}  (3 B)",
                f"  重复副本  {base / 'nested' / 'copy.txt'}  (3 B)",
                "重复组 2（可回收 2 B）",
                f"  建议保留  {base / 'b.bin'}  (2 B)",
                f"  重复副本  {base / 'c.bin'}  (2 B)",
                "可回收空间总计 5 B",
            ],
        )

    def test_no_duplicates_is_a_success(self):
        (self.root / "a.txt").write_bytes(b"abc")
        (self.root / "b.txt").write_bytes(b"xyz")

        result = self.run_cli(self.root)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.stdout.splitlines(), ["未发现重复文件。", "可回收空间总计 0 B"])

    def test_three_copies_reclaim_two_file_sizes(self):
        for name in ("a", "b", "c"):
            (self.root / name).write_bytes(b"x" * 1536)

        result = self.run_cli(self.root)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("重复组 1（可回收 3.00 KB）", result.stdout)
        self.assertEqual(result.stdout.count("(1.50 KB)"), 3)
        self.assertIn("可回收空间总计 3.00 KB", result.stdout)

    def test_json_duplicate_groups(self):
        nested = self.root / "子目录"
        nested.mkdir()
        (self.root / "a.txt").write_bytes(b"abc")
        (nested / "副本 1.txt").write_bytes(b"abc")
        (self.root / "b.bin").write_bytes(b"\x00\xff")
        (self.root / "c.bin").write_bytes(b"\x00\xff")
        (self.root / "unique.txt").write_bytes(b"xyz")

        result = self.run_cli(self.root.name, "--json")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        base = Path(self.root.name)
        self.assertEqual(
            json.loads(result.stdout),
            {
                "groups": [
                    {
                        "size": 3,
                        "size_human": "3 B",
                        "hash": hashlib.sha256(b"abc").hexdigest(),
                        "paths": [
                            str(base / "a.txt"),
                            str(base / "子目录" / "副本 1.txt"),
                        ],
                        "keep": str(base / "a.txt"),
                        "duplicates": [str(base / "子目录" / "副本 1.txt")],
                        "reclaimable": 3,
                        "reclaimable_human": "3 B",
                    },
                    {
                        "size": 2,
                        "size_human": "2 B",
                        "hash": hashlib.sha256(b"\x00\xff").hexdigest(),
                        "paths": [str(base / "b.bin"), str(base / "c.bin")],
                        "keep": str(base / "b.bin"),
                        "duplicates": [str(base / "c.bin")],
                        "reclaimable": 2,
                        "reclaimable_human": "2 B",
                    },
                ],
                "total_reclaimable": 5,
                "total_reclaimable_human": "5 B",
            },
        )

    def test_json_totals_use_exact_bytes_before_rounding(self):
        for name in ("a", "b", "c"):
            (self.root / name).write_bytes(b"x" * 1535)
        for name in ("d", "e"):
            (self.root / name).write_bytes(b"y" * 1030)

        result = self.run_cli(self.root, "--json")

        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        first, second = report["groups"]
        self.assertEqual(first["size_human"], "1.50 KB")
        self.assertEqual(first["reclaimable"], 3070)
        self.assertEqual(first["reclaimable_human"], "3.00 KB")
        self.assertEqual(second["reclaimable"], 1030)
        self.assertEqual(second["reclaimable_human"], "1.01 KB")
        self.assertEqual(report["total_reclaimable"], 4100)
        self.assertEqual(report["total_reclaimable_human"], "4.00 KB")

    def test_json_no_duplicates_returns_empty_groups(self):
        (self.root / "a.txt").write_bytes(b"abc")
        (self.root / "b.txt").write_bytes(b"xyz")

        result = self.run_cli("--json", self.root)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(
            json.loads(result.stdout),
            {"groups": [], "total_reclaimable": 0, "total_reclaimable_human": "0 B"},
        )

    def test_help_shows_path_argument(self):
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PATH", result.stdout)
        self.assertIn("--json", result.stdout)
        self.assertIn("--keep", result.stdout)

    def test_keep_suggestions_leave_files_unchanged(self):
        paths = [self.root / name for name in ("a", "b", "c")]
        for path, timestamp in zip(paths, (1_700_000_010, 1_700_000_000, 1_700_000_020)):
            path.write_bytes(b"abc")
            os.utime(path, (timestamp, timestamp))

        def snapshot():
            return {
                p.name: (p.read_bytes(), p.stat().st_mtime_ns)
                for p in self.root.iterdir()
            }

        before = snapshot()
        for strategy, expected in zip(("first", "oldest", "newest"), paths):
            with self.subTest(keep=strategy):
                others = [str(path) for path in paths if path != expected]
                result = self.run_cli(self.root, "--keep", strategy, "--json")
                self.assertEqual(result.returncode, 0, result.stderr)
                group, = json.loads(result.stdout)["groups"]
                self.assertEqual(group["paths"], [str(path) for path in paths])
                self.assertEqual(group["keep"], str(expected))
                self.assertEqual(group["duplicates"], others)
                self.assertEqual(group["reclaimable"], 6)
                self.assertEqual(snapshot(), before)

                result = self.run_cli(self.root, f"--keep={strategy}")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f"建议保留  {expected}  (3 B)", result.stdout)
                for path in others:
                    self.assertIn(f"重复副本  {path}  (3 B)", result.stdout)
                self.assertEqual(snapshot(), before)

    def test_unknown_keep_strategy_is_rejected(self):
        result = self.run_cli(self.root, "--keep", "unknown")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--keep", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_path_is_required(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 2)
        self.assertIn("PATH", result.stderr)

    def test_missing_directory_is_not_reported_as_no_duplicates(self):
        result = self.run_cli("missing")
        self.assertEqual(result.returncode, 2)
        self.assertIn("missing", result.stderr)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
