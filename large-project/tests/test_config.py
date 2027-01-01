"""Configuration errors and the boundary between filtering and traversal."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from treeledger.config import load_policy
from treeledger.errors import PolicyError
from treeledger.scanner import scan


class ConfigTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.config = self.base / "rules.toml"

    def test_malformed_documents_do_not_echo_input(self):
        for document in (
            b'[scan]\nexclude = ["marker\xff"]',
            b'[scan]\nexclude = ["marker"',
            b'[scan]\nexclude = ["../marker"]',
            b'[scan]\nexclude = ["marker", 1]',
            b'[scan]\nexclude_dirs = "marker"',
            b'[scan]\nmarker = []',
            b'[scan]\nexclude = []\n[marker]',
            b'scan = "marker"',
            b'[scan] # marker',
        ):
            with self.subTest(document=document):
                self.config.write_bytes(document)
                with self.assertRaises(PolicyError) as error:
                    load_policy(self.config)
                self.assertNotIn("marker", str(error.exception))

    def test_reject_missing_file_directory_and_fifo(self):
        fifo = self.base / "pipe"
        os.mkfifo(fifo)
        open_fd = os.open

        def checked_open(path, flags):
            # Avoid hanging the test suite if the nonblocking flag regresses.
            self.assertTrue(flags & os.O_NONBLOCK)
            return open_fd(path, flags)

        for path in (self.config, self.base, fifo):
            with self.subTest(path=path), patch("treeledger.config.os.open", checked_open):
                with self.assertRaises(PolicyError):
                    load_policy(path)

    def test_invalid_config_path_is_a_policy_error(self):
        for name in ("bad\0path", "bad\ud800path"):
            with self.subTest(name=name), self.assertRaisesRegex(PolicyError, "cannot read"):
                load_policy(self.base / name)

    def test_reject_scalar_cli_options_instead_of_iterating_characters(self):
        for field in ("exclude", "exclude_dirs"):
            for value in ("*.tmp", b"*.tmp", bytearray(), None):
                with self.subTest(field=field, value=value), self.assertRaises(PolicyError):
                    load_policy(**{field: value})

    def test_exclusions_skip_opening_files_and_directories_but_never_the_root(self):
        root = self.base / "cache"
        for name in ("src/cache/hidden", "src/drop.tmp", "src/keep", "src/log.tmp/keep"):
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        self.config.write_text('[scan]\nexclude_dirs = ["cache/"]', encoding="utf-8")
        policy = load_policy(self.config, exclude=["*.tmp"])
        with patch("treeledger.scanner.os.open", wraps=os.open) as opened:
            snapshot = scan(root, policy=policy)
        names = [call.args[0] for call in opened.call_args_list]
        self.assertNotIn("cache", names)
        self.assertNotIn("drop.tmp", names)
        self.assertEqual(
            [entry.path for entry in snapshot.entries], ["src/keep", "src/log.tmp/keep"],
        )
        self.assertEqual(snapshot.policy, policy)
