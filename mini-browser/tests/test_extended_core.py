"""Additional offline regression coverage for edge cases and public APIs."""
import json
import tempfile
import time
import unittest
from pathlib import Path

from minibrowser.bookmarks import Bookmark, BookmarkTree, import_netscape
from minibrowser.downloads import DownloadManager, collision_free_path, filename_from_url, sanitize_filename
from minibrowser.history import HistoryStore
from minibrowser.privacy import BlockList, CookiePolicy, PrivacyState
from minibrowser.reader import extract_links, find_in_page, readable_text
from minibrowser.search import ENGINES, get_engine, search_url
from minibrowser.session import load_session, save_session
from minibrowser.settings import SettingsStore
from minibrowser.tabs import Tab, TabManager
from minibrowser.urltools import URLSecurityError, is_allowed_url, normalize_input


class ExtendedURLTests(unittest.TestCase):
    def test_http_defaults_and_ports(self):
        self.assertEqual(normalize_input("http://Example.com").value, "http://example.com/")
        self.assertEqual(normalize_input("https://Example.com:444/a").value, "https://example.com:444/a")
        self.assertEqual(normalize_input("http://Example.com:80/a").value, "http://example.com/a")

    def test_ipv6_and_file_localhost(self):
        self.assertEqual(normalize_input("http://[::1]:8080").value, "http://[::1]:8080/")
        self.assertEqual(normalize_input("file://localhost/tmp/x").value, "file:///tmp/x")

    def test_rejected_inputs(self):
        for value in ("", "http://", "http://example.com:bad", "file://host/a", "about:settings"):
            if value == "":
                self.assertTrue(normalize_input(value).is_search)
            else:
                with self.assertRaises((URLSecurityError, ValueError)):
                    normalize_input(value)

    def test_custom_search_template(self):
        result = normalize_input("one two", "https://search.test/?q=%s")
        self.assertEqual(result.value, "https://search.test/?q=one%20two")
        self.assertTrue(is_allowed_url("about:home"))

    def test_unicode_and_fragments(self):
        self.assertEqual(normalize_input("https://例え.テスト/a?q=1#top").value, "https://xn--r8jz45g.xn--zckzah/a?q=1#top")
        with self.assertRaises(URLSecurityError): normalize_input("http://exa mple.test")


class ExtendedTabTests(unittest.TestCase):
    def test_tab_back_forward_boundaries(self):
        tab = Tab(); self.assertIsNone(tab.back()); self.assertIsNone(tab.forward())
        tab.navigate("https://one"); tab.navigate("https://two"); self.assertEqual(tab.back(), "https://one"); self.assertEqual(tab.forward(), "https://two")
        tab.navigate("https://three"); self.assertIsNone(tab.forward()); self.assertEqual(tab.history_urls, ["https://one", "https://two", "https://three"])

    def test_manager_close_and_pin(self):
        manager = TabManager(); first = manager.active; second = manager.add("https://second")
        self.assertEqual(manager.active.tab_id, second.tab_id); self.assertTrue(manager.close(second.tab_id)); self.assertEqual(manager.active.tab_id, first.tab_id)
        self.assertFalse(manager.pin("missing")); self.assertTrue(manager.pin(first.tab_id)); self.assertFalse(manager.close(first.tab_id)); self.assertTrue(manager.pin(first.tab_id, False)); self.assertIsNone(manager.close("missing"))

    def test_recently_closed_limit_and_reopen_ids(self):
        manager = TabManager(); manager.pin(manager.active.tab_id, False)
        created=[]
        for index in range(25):
            tab=manager.add(f"https://{index}.test"); created.append(tab.tab_id); manager.close(tab.tab_id)
        self.assertEqual(len(manager.recently_closed), 20); reopened=manager.reopen_last_closed(); self.assertIsNotNone(reopened); self.assertNotIn(reopened.tab_id, created)

    def test_session_atomic_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"nested"/"session.json"; manager=TabManager(); manager.active.private=True; manager.active.navigate("about:blank"); save_session(manager,path)
            self.assertTrue(path.exists()); restored=load_session(path); self.assertTrue(restored.active.private); self.assertEqual(restored.active.url,"about:blank")
            path.write_text("null",encoding="utf-8"); self.assertEqual(len(load_session(path).tabs),1)


class ExtendedHistoryTests(unittest.TestCase):
    def test_private_visits_are_not_stored(self):
        history=HistoryStore(); history.add_visit("https://private",private=True); self.assertEqual(history.visit_count("https://private"),0); history.close()

    def test_title_and_limit(self):
        history=HistoryStore()
        for i in range(10): history.add_visit(f"https://{i}.test",f"Title {i}",when=i+1)
        rows=history.search("",limit=3); self.assertEqual(len(rows),3); self.assertEqual(rows[0]["url"],"https://9.test"); history.close()

    def test_prune_by_age_and_clear(self):
        history=HistoryStore(); history.add_visit("https://old",when=1); history.add_visit("https://new",when=10); self.assertEqual(history.prune(older_than=5),1); self.assertEqual(history.visit_count("https://old"),0); history.clear(); self.assertEqual(history.search(),[]); history.close()

    def test_reopen_file_database(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"history.sqlite"; first=HistoryStore(path); first.add_visit("https://persist"); first.close(); second=HistoryStore(path); self.assertEqual(second.visit_count("https://persist"),1); second.close()


class ExtendedBookmarkTests(unittest.TestCase):
    def test_tree_walk_and_find(self):
        tree=BookmarkTree(); folder=tree.add_folder("Folder"); tree.add_bookmark("One","https://one",folder); tree.add_bookmark("Two","https://two")
        self.assertEqual([item.title for item in tree.walk()], ["Folder","One","Two"]); self.assertEqual(len(tree.find_url("https://one")),1)

    def test_invalid_nodes_are_ignored(self):
        tree=BookmarkTree.from_json(json.dumps({"title":"Root","folder":True,"children":[None,{"title":3},{"title":"ok","url":"https://ok"},{"title":"bad","url":3}]}))
        self.assertEqual([x.title for x in tree.walk()], ["ok"])

    def test_nested_netscape_import(self):
        html='''<DL><p><DT><H3>Folder</H3><DL><p><DT><A HREF="https://nested">Nested</A></DL><p></DL>'''
        tree=import_netscape(html); self.assertEqual(tree.find_url("https://nested")[0].title,"Nested"); self.assertEqual(tree.root.children[0].title,"Folder"); self.assertTrue(tree.root.children[0].folder)

    def test_json_unicode_roundtrip(self):
        tree=BookmarkTree(); tree.add_bookmark("日本語","https://example.test"); restored=BookmarkTree.from_json(tree.to_json()); self.assertEqual(restored.walk().__next__().title,"日本語")


class ExtendedSettingsSearchTests(unittest.TestCase):
    def test_all_engines(self):
        self.assertEqual(set(ENGINES), {"google","duckduckgo","bing"})
        for name in ENGINES: self.assertIn("q=", get_engine(name).search_url("x"))

    def test_unknown_engine(self):
        with self.assertRaises(ValueError): get_engine("unknown")
        with self.assertRaises(ValueError): SettingsStore().set("theme","neon")

    def test_settings_update_and_no_path(self):
        store=SettingsStore(); store.update({"homepage":"https://home","desktop_ua":True}); self.assertTrue(store.get("desktop_ua")); store.save()

    def test_settings_corruption(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"settings.json"; path.write_text("[]",encoding="utf-8"); store=SettingsStore(path); self.assertEqual(store.get("homepage"),"about:home")


class ExtendedPrivacyTests(unittest.TestCase):
    def test_blocklist_comments_and_urls(self):
        block=BlockList.from_lines("# comment\n||ads.test^\n0.0.0.0 ignored.test\n")
        self.assertTrue(block.matches("https://sub.ads.test/a")); self.assertFalse(block.matches("https://ads.test.evil/a"))

    def test_cookie_modes(self):
        for policy, expected in ((CookiePolicy.ALLOW_ALL,True),(CookiePolicy.BLOCK_THIRD_PARTY,False),(CookiePolicy.BLOCK_ALL,False)):
            state=PrivacyState(cookies=policy); self.assertEqual(state.should_send_cookie(same_site=False),expected)

    def test_private_flag_and_tracker_allow(self):
        state=PrivacyState(private=True,trackers=BlockList({"tracker.test"})); state.trackers.allow("tracker.test"); self.assertFalse(state.should_block_request("https://tracker.test")); self.assertTrue(state.private)


class ExtendedReaderTests(unittest.TestCase):
    def test_all_skipped_sections(self):
        text=readable_text('<header>h</header><main>keep <aside>a</aside><footer>f</footer></main>'); self.assertEqual(text,"keep")

    def test_link_without_text_and_relative(self):
        links=extract_links('<a href="/relative"></a><a href="https://e"> visible </a>'); self.assertEqual(links[0].href,"/relative"); self.assertEqual(links[1].text,"visible")

    def test_find_overlapping_boundary(self):
        self.assertEqual([(m.start,m.end,m.text) for m in find_in_page("aaaa","aa")],[(0,2,"aa"),(2,4,"aa")])


class ExtendedDownloadTests(unittest.TestCase):
    def test_filename_helpers(self):
        self.assertEqual(filename_from_url("https://e/path/file.txt?q=1"),"file.txt"); self.assertEqual(filename_from_url("https://e/"),"download"); self.assertEqual(sanitize_filename("  ..  "),"_")

    def test_collision_suffixes(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory,"a.txt").write_text("a"); Path(directory,"a (1).txt").write_text("b"); self.assertEqual(collision_free_path(directory,"a.txt").name,"a (2).txt")

    def test_failure_and_state_reload(self):
        with tempfile.TemporaryDirectory() as directory:
            state=Path(directory)/"state.json"; manager=DownloadManager(directory,state); task=manager.new_task("https://e/f","f")
            result=manager.start(task,lambda url,offset: (_ for _ in ()).throw(RuntimeError("offline"))); self.assertEqual(result.status,"failed"); self.assertIn("offline",result.error)
            restored=DownloadManager(directory,state); self.assertEqual(len(restored.load()),1)

    def test_cancel_before_write(self):
        with tempfile.TemporaryDirectory() as directory:
            manager=DownloadManager(directory); task=manager.new_task("https://e/c","c"); manager.start(task,lambda u,o:[b"x"],cancel=lambda:True); self.assertFalse(Path(task.path).exists())


if __name__ == "__main__":
    unittest.main()
