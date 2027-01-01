"""Contract-level tests for persistence boundaries and empty-state behavior."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from minibrowser.bookmarks import Bookmark, BookmarkTree, load_json, save_json
from minibrowser.downloads import DownloadManager
from minibrowser.history import HistoryStore
from minibrowser.privacy import clear_data
from minibrowser.reader import find_in_page, readable_text
from minibrowser.session import load_session
from minibrowser.settings import SettingsStore
from minibrowser.tabs import TabManager


class PersistenceContractTests(unittest.TestCase):
    def test_bookmark_file_helpers(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bookmarks.json"
            tree = BookmarkTree()
            tree.add_folder("Folder")
            save_json(tree, path)
            loaded = load_json(path)
            self.assertEqual(loaded.root.title, "Bookmarks")
            self.assertEqual(loaded.root.children[0].title, "Folder")

    def test_session_missing_path(self):
        with tempfile.TemporaryDirectory() as directory:
            manager = load_session(Path(directory) / "missing.json")
            self.assertEqual(len(manager.tabs), 1)
            self.assertEqual(manager.active.url, "about:newtab")

    def test_settings_default_values(self):
        store = SettingsStore()
        self.assertEqual(store.get("homepage"), "about:home")
        self.assertEqual(store.get("newtab"), "about:newtab")
        self.assertEqual(store.get("theme"), "system")
        self.assertIsNone(store.get("missing"))

    def test_settings_save_creates_parent(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "one" / "two" / "settings.json"
            store = SettingsStore(path)
            store.set("theme", "dark")
            store.save()
            self.assertEqual(SettingsStore(path).get("theme"), "dark")


class HistoryContractTests(unittest.TestCase):
    def test_empty_history_shapes(self):
        history = HistoryStore()
        self.assertEqual(history.search("anything"), [])
        self.assertEqual(history.visit_count("https://missing"), 0)
        self.assertEqual(history.prune(max_rows=0), 0)
        history.close()

    def test_duplicate_titles_are_grouped(self):
        history = HistoryStore()
        history.add_visit("https://same", "Title", when=1)
        history.add_visit("https://same", "Title", when=2)
        rows = history.search("same")
        self.assertEqual(rows[0]["visit_count"], 2)
        history.close()

    def test_prune_keeps_latest_rows(self):
        history = HistoryStore()
        for index in range(4):
            history.add_visit(f"https://{index}", when=index + 1)
        self.assertEqual(history.prune(max_rows=2), 2)
        self.assertEqual(history.visit_count("https://3"), 1)
        self.assertEqual(history.visit_count("https://0"), 0)
        history.close()


class PrivacyClearContractTests(unittest.TestCase):
    def test_clear_file_scopes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "cache").mkdir()
            (root / "cookies").write_text("cookie")
            cleared = clear_data({"cache", "cookies"}, data_dir=root)
            self.assertEqual(cleared, {"cache", "cookies"})
            self.assertFalse((root / "cache").exists())
            self.assertFalse((root / "cookies").exists())

    def test_clear_bookmarks_scope(self):
        tree = BookmarkTree()
        tree.add_bookmark("Saved", "https://saved")
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(clear_data({"bookmarks"}, data_dir=directory, bookmarks=tree), {"bookmarks"})
            self.assertEqual(list(tree.walk()), [])


class DownloadContractTests(unittest.TestCase):
    def test_progress_total_and_callback(self):
        with tempfile.TemporaryDirectory() as directory:
            manager = DownloadManager(directory)
            task = manager.new_task("https://example/download", "data.bin", total=4)
            progress = []
            manager.start(task, lambda url, offset: [b"ab", b"cd"], on_progress=lambda item: progress.append(item.progress))
            self.assertEqual(task.received, 4)
            self.assertEqual(progress, [0.5, 1.0])
            self.assertEqual(task.status, "complete")

    def test_cancel_after_first_chunk(self):
        with tempfile.TemporaryDirectory() as directory:
            manager = DownloadManager(directory)
            task = manager.new_task("https://example/download", "data.bin")
            calls = [0]
            def cancel():
                calls[0] += 1
                return calls[0] > 2
            manager.start(task, lambda url, offset: [b"a", b"b"], cancel=cancel)
            self.assertEqual(task.status, "cancelled")
            self.assertEqual(Path(task.path).read_bytes(), b"a")


class ReaderContractTests(unittest.TestCase):
    def test_case_sensitive_unicode_find(self):
        matches = find_in_page("Straße STRASSE", "strasse")
        self.assertEqual(len(matches), 2)
        self.assertEqual(matches[1].text, "STRASSE")

    def test_find_empty_and_long_needle(self):
        self.assertEqual(find_in_page("abc", "abcd"), [])
        self.assertEqual(find_in_page("abc", ""), [])


class CLIContractTests(unittest.TestCase):
    def test_no_arguments_prints_help(self):
        result = subprocess.run([sys.executable, "-m", "minibrowser"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn("Minimalist MiniBrowser", result.stdout)

    def test_custom_search_open(self):
        result = subprocess.run([sys.executable, "-m", "minibrowser", "--open", "cats and dogs"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn("cats%20and%20dogs", result.stdout)


if __name__ == "__main__":
    unittest.main()

class MoreBoundaryContractTests(unittest.TestCase):
    def test_tab_manager_active_fallback(self):
        manager = TabManager()
        manager.active_id = "gone"
        self.assertEqual(manager.active.url, "about:newtab")

    def test_bookmark_folder_requires_folder_parent(self):
        tree = BookmarkTree()
        item = tree.add_bookmark("item", "https://item")
        with self.assertRaises(ValueError):
            item.add(Bookmark("nested", "https://nested"))

    def test_download_non_bytes_is_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            manager = DownloadManager(directory)
            task = manager.new_task("https://example/bad", "bad")
            manager.start(task, lambda url, offset: ["text"])
            self.assertEqual(task.status, "failed")

    def test_history_limit_is_bounded(self):
        history = HistoryStore()
        for index in range(3):
            history.add_visit(str(index), when=index)
        self.assertLessEqual(len(history.search("", limit=100000)), 3)
        history.close()

    def test_settings_type_rejection(self):
        settings = SettingsStore()
        with self.assertRaises(ValueError): settings.set("download_dir", None)
        with self.assertRaises(ValueError): settings.set("unknown", "value")

    def test_reader_handles_malformed_markup(self):
        self.assertIn("text", readable_text("<p><b>text"))

    def test_cli_history_search_empty_database(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, "-m", "minibrowser", "--history-search", "x", "--history", str(Path(directory) / "history.sqlite")], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout.strip(), "[]")

    def test_search_template_rejects_non_http(self):
        from minibrowser.search import SearchEngine
        with self.assertRaises(ValueError): SearchEngine("bad", "file:///tmp/%s").search_url("x")

    def test_clear_unknown_scope_has_no_side_effect(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError): clear_data({"unknown"}, data_dir=directory)
            self.assertEqual(list(Path(directory).iterdir()), [])
