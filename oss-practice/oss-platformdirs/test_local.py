"""本地运行：python3 -B -m unittest -v test_local"""

import logging
import os
import sys
import unittest
from contextlib import nullcontext, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType
from unittest.mock import patch

# 直接加载本项目源码。未构建时只在内存中补齐版本信息。
SRC = Path(__file__).resolve().parent / "src"
if not (SRC / "platformdirs" / "version.py").is_file():
    version = ModuleType("platformdirs.version")
    version.__version__ = "0+local"
    version.__version_tuple__ = (0, "local")
    sys.modules.setdefault(version.__name__, version)

with patch.object(sys, "path", [str(SRC), str(SRC.parent), *sys.path]):
    import platformdirs as pd
    from examples_local import ex05_compose, ex06_options

if Path(pd.__file__).resolve() != SRC / "platformdirs" / "__init__.py":
    raise ImportError("测试必须使用当前项目 src/platformdirs 下的源码")

from platformdirs.testing import isolated_dirs
from platformdirs.unix import Unix


class TestPlatformDirs(unittest.TestCase):
    FILE_KINDS = ("data", "config", "cache", "state", "log", "runtime")

    def setUp(self):
        tmp = self.enterContext(TemporaryDirectory())
        self.root = self.enterContext(isolated_dirs(tmp))
        self.dirs = pd.PlatformDirs("MyApp")

    def test_user_data_function_and_property(self):
        expected = self.root / "user_data" / "MyApp"
        self.assertEqual(pd.user_data_dir("MyApp"), str(expected))
        self.assertEqual(pd.user_data_path("MyApp"), expected)
        self.assertEqual(self.dirs.user_data_dir, str(expected))
        self.assertEqual(self.dirs.user_data_path, expected)

    def test_config_paths_are_scoped_by_app_and_version(self):
        dirs = pd.PlatformDirs("MyApp", version="2.0")
        self.assertEqual(dirs.user_config_path, self.root / "user_config" / "MyApp" / "2.0")
        self.assertEqual(dirs.site_config_path, self.root / "site_config" / "MyApp" / "2.0")
        self.assertEqual(pd.user_config_path("MyApp", version="2.0"), dirs.user_config_path)

    def test_empty_appname_omits_version(self):
        for name in (None, ""):
            with self.subTest(appname=name):
                self.assertEqual(pd.user_data_path(name, version="2.0"), self.root / "user_data")

    def test_empty_version_keeps_app_directory(self):
        for version in (None, ""):
            with self.subTest(version=version):
                path = pd.user_config_path("MyApp", version=version)
                self.assertEqual(path, self.root / "user_config" / "MyApp")

    def test_unicode_spaces_and_punctuation_are_preserved(self):
        name = "示例 应用 #1"
        self.assertEqual(pd.user_data_path(name, version="β"), self.root / "user_data" / name / "β")

    def test_long_appname_is_not_truncated_on_lookup(self):
        # 只计算路径，不要求文件系统支持实际创建这么长的目录名。
        name = "a" * 4096
        self.assertEqual(pd.user_cache_path(name), self.root / "user_cache" / name)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_invalid_directory_components_raise_value_error(self):
        for field in ("appname", "appauthor", "version"):
            for value in ("../other", "/absolute", "a\x00b"):
                with self.subTest(field=field, value=value):
                    with self.assertRaises(ValueError):
                        pd.PlatformDirs(**{field: value})

    def test_invalid_assignment_preserves_previous_setting(self):
        dirs = pd.PlatformDirs("MyApp", "MyCompany", version="2.0")
        for field, value in (("appname", "/other"), ("appauthor", "../other"), ("version", "2\x00")):
            with self.subTest(field=field):
                previous = getattr(dirs, field)
                with self.assertRaisesRegex(ValueError, field):
                    setattr(dirs, field, value)
                self.assertEqual(getattr(dirs, field), previous)

    def test_cache_lookup_does_not_create_directories_by_default(self):
        self.assertEqual(self.dirs.user_cache_path, self.root / "user_cache" / "MyApp")
        self.assertFalse((self.root / "user_cache").exists())

    def test_ensure_exists_creates_cache_and_parents(self):
        cache = pd.user_cache_path("MyApp", version="2.0", ensure_exists=True)
        self.assertEqual(cache, self.root / "user_cache" / "MyApp" / "2.0")
        self.assertTrue(cache.is_dir())

    def test_place_config_file_creates_only_parents(self):
        path = self.dirs.place_config_file("ui/settings.json")
        self.assertEqual(path, self.dirs.user_config_path / "ui" / "settings.json")
        self.assertTrue(path.parent.is_dir())
        self.assertFalse(path.exists())

    def test_place_config_file_requires_a_filename(self):
        for name in ("", ".", "ui/", "ui/."):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    self.dirs.place_config_file(name)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_config_file_methods_reject_invalid_paths_without_creating_directories(self):
        dirs = pd.PlatformDirs("MyApp", ensure_exists=True)
        for method in (dirs.place_config_file, dirs.find_config_file, dirs.find_config_files):
            for name in (self.root / "absolute.json", Path("../other.json"), "bad\x00name"):
                with self.subTest(method=method.__name__, name=name):
                    with self.assertRaises(ValueError):
                        method(name)
                    self.assertEqual(list(self.root.iterdir()), [])

    def test_file_methods_reject_non_path_inputs(self):
        for method in (self.dirs.place_data_file, self.dirs.find_data_file, self.dirs.find_data_files):
            for name in (None, 42):
                with self.subTest(method=method.__name__, name=name):
                    with self.assertRaises(TypeError):
                        method(name)

    def test_place_config_file_preserves_file_blocking_parent_directory(self):
        existing = self.dirs.place_config_file("ui")
        existing.write_text("original", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            self.dirs.place_config_file("ui/settings.json")
        self.assertEqual(existing.read_text(encoding="utf-8"), "original")

    def test_find_config_skips_directory_with_matching_name(self):
        name = "settings.json"
        (self.dirs.user_config_path / name).mkdir(parents=True)
        self.assertIsNone(self.dirs.find_config_file(name))
        self.assertEqual(self.dirs.find_config_files(name), [])

        site_file = self.dirs.site_config_path / name
        site_file.parent.mkdir(parents=True)
        site_file.touch()
        self.assertEqual(self.dirs.find_config_file(name), site_file)
        self.assertEqual(self.dirs.find_config_files(name), [site_file])

    def test_find_treats_overlong_filename_as_missing(self):
        self.dirs.user_data_path.mkdir(parents=True)
        name = "x" * 4096
        self.assertIsNone(self.dirs.find_data_file(name))
        self.assertEqual(self.dirs.find_data_files(name), [])

    def test_find_config_ignores_empty_names_and_directory_suffixes(self):
        self.dirs.place_config_file("settings.json").touch()
        for name in ("", ".", "settings.json/", "settings.json/."):
            with self.subTest(name=name):
                self.assertIsNone(self.dirs.find_config_file(name))
                self.assertEqual(self.dirs.find_config_files(name), [])

    def test_find_missing_config_does_not_create_directories(self):
        dirs = pd.PlatformDirs("MyApp", ensure_exists=True)
        self.assertIsNone(dirs.find_config_file("settings.json"))
        self.assertEqual(dirs.find_config_files("settings.json"), [])
        self.assertEqual(list(self.root.iterdir()), [])

    def test_find_config_prefers_user_then_site(self):
        name = "settings.json"
        site = self.dirs.site_config_path / name
        site.parent.mkdir(parents=True)
        site.write_text("{}", encoding="utf-8")
        self.assertEqual(self.dirs.find_config_file(name), site)

        user = self.dirs.place_config_file(name)
        user.write_text('{"batch_size": 2}', encoding="utf-8")
        self.assertEqual(self.dirs.find_config_file(name), user)
        self.assertEqual(self.dirs.find_config_files(name), [user, site])

    def test_state_survives_new_instance(self):
        state = self.dirs.place_state_file("next.txt")
        state.write_text("4", encoding="utf-8")
        restored = pd.PlatformDirs("MyApp").user_state_path / "next.txt"
        self.assertEqual(restored.read_text(encoding="utf-8"), "4")

    def test_directory_iterators_by_kind(self):
        for kind in self.FILE_KINDS:
            with self.subTest(kind=kind):
                expected = [self.root / f"{scope}_{kind}" / "MyApp" for scope in ("user", "site")]
                iter_dirs = getattr(self.dirs, f"iter_{kind}_dirs")
                iter_paths = getattr(self.dirs, f"iter_{kind}_paths")
                self.assertEqual(list(iter_dirs()), [str(path) for path in expected])
                self.assertEqual(list(iter_paths()), expected)

    def test_file_placement_and_search_by_kind(self):
        dirs = pd.PlatformDirs("单词卡片 📚", version="β1")
        for kind in self.FILE_KINDS:
            for name in ("sample.txt", Path("主题/Café 配色.json")):
                with self.subTest(kind=kind, name=name):
                    place = getattr(dirs, f"place_{kind}_file")
                    find_one = getattr(dirs, f"find_{kind}_file")
                    find_all = getattr(dirs, f"find_{kind}_files")
                    relative = Path("单词卡片 📚/β1") / name
                    user = self.root / f"user_{kind}" / relative
                    site = self.root / f"site_{kind}" / relative

                    # 先只有共享文件，准备用户路径本身不会改变查找结果。
                    site.parent.mkdir(parents=True, exist_ok=True)
                    site.touch()
                    self.assertEqual(place(name), user)
                    self.assertTrue(user.parent.is_dir())
                    self.assertFalse(user.exists())
                    self.assertEqual(find_one(name), site)

                    user.touch()
                    self.assertEqual(find_one(name), user)
                    self.assertEqual(find_all(name), [user, site])


class TestEx05Compose(unittest.TestCase):
    def setUp(self):
        # 由测试负责清理临时目录，以便在示例返回后检查真实日志文件。
        tmp = self.enterContext(TemporaryDirectory())
        self.root = Path(tmp)
        self.logger = logging.Logger("WordCards")
        with (
            patch.object(ex05_compose, "TemporaryDirectory", return_value=nullcontext(tmp)),
            patch.object(logging, "getLogger", return_value=self.logger),
            redirect_stdout(StringIO()) as output,
        ):
            ex05_compose.main()
        self.lines = output.getvalue().splitlines()

    def test_user_log_level_overrides_shared_setting_but_keeps_batch_size(self):
        shared = Path("site_config/WordCards/settings.ini")
        user = Path("user_config/WordCards/settings.ini")
        self.assertEqual(self.lines[:2], [f"加载配置 {shared}", f"加载配置 {user}"])
        self.assertIn("batch_size = 2", self.lines)
        self.assertEqual(self.logger.level, logging.INFO)

    def test_log_contains_only_info_and_handler_is_detached(self):
        path = self.root / "user_log" / "WordCards" / "review.log"
        self.assertEqual(path.read_text(encoding="utf-8").splitlines(), ["INFO 本次复习 2 张卡片"])
        self.assertEqual(self.logger.handlers, [])


@unittest.skipUnless(pd.PlatformDirs is Unix, "仅验证 Unix 的目录规则")
class TestUnixDirectories(unittest.TestCase):
    def setUp(self):
        # 直接测试 Unix 实现，使用临时主目录和可控的 XDG 设置。
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, {"HOME": str(self.home)}, clear=True))

    def test_default_user_directories(self):
        dirs = pd.PlatformDirs("MyApp")
        self.assertEqual(dirs.user_data_path, self.home / ".local/share/MyApp")
        self.assertEqual(dirs.user_config_path, self.home / ".config/MyApp")
        self.assertEqual(dirs.user_cache_path, self.home / ".cache/MyApp")
        self.assertEqual(dirs.user_state_path, self.home / ".local/state/MyApp")

    def test_log_subdirectory_depends_on_opinion(self):
        state = pd.user_state_path("MyApp")
        self.assertEqual(pd.user_log_path("MyApp"), state / "log")
        self.assertEqual(pd.user_log_path("MyApp", opinion=False), state)

    def test_ex06_creates_only_log_tree_and_restores_environment(self):
        with (
            patch.object(ex06_options, "TemporaryDirectory", return_value=nullcontext(str(self.home))),
            redirect_stdout(StringIO()),
        ):
            ex06_options.main()
        self.assertTrue((self.home / "state/WordCards/log").is_dir())
        self.assertFalse((self.home / "user-config").exists())
        self.assertFalse((self.home / "site-config").exists())
        self.assertEqual(dict(os.environ), {"HOME": str(self.home)})

    def test_ex06_log_directory_is_created_on_first_read(self):
        os.environ["XDG_STATE_HOME"] = str(self.home / "state")
        for opinion in (True, False):
            with self.subTest(opinion=opinion):
                app = "WithLog" if opinion else "WithoutLog"
                state = self.home / "state" / app
                dirs = Unix(app, opinion=opinion, ensure_exists=True)
                self.assertFalse(state.exists())
                self.assertEqual(dirs.user_log_path, state / "log" if opinion else state)
                self.assertTrue(state.is_dir())
                self.assertEqual((state / "log").is_dir(), opinion)

    def test_ex06_config_redirect_requires_root_and_opt_in(self):
        user = self.home / "user-config"
        site = self.home / "site-config"
        os.environ.update(XDG_CONFIG_HOME=str(user), XDG_CONFIG_DIRS=str(site))
        for uid, enabled, expected in ((0, False, user), (0, True, site), (1000, True, user), (1000, False, user)):
            with self.subTest(uid=uid, enabled=enabled), patch("platformdirs.unix.geteuid", return_value=uid):
                dirs = Unix("WordCards", use_site_for_root=enabled)
                self.assertEqual(dirs.user_config_path, expected / "WordCards")

    def test_xdg_config_home_overrides_default(self):
        os.environ["XDG_CONFIG_HOME"] = str(self.home / "config")
        self.assertEqual(pd.user_config_path("MyApp"), self.home / "config/MyApp")

    def test_empty_or_relative_xdg_config_home_uses_default(self):
        for value in ("", "relative/config", "~/config"):
            with self.subTest(value=value):
                os.environ["XDG_CONFIG_HOME"] = value
                self.assertEqual(pd.user_config_path("MyApp"), self.home / ".config/MyApp")

    def test_missing_home_without_account_lookup_raises_runtime_error(self):
        del os.environ["HOME"]
        # 模拟无法查询系统账户的环境，避免读取真实用户信息。
        with patch.dict(sys.modules, {"pwd": None}):
            with self.assertRaisesRegex(RuntimeError, "home directory"):
                pd.user_config_path("MyApp")

    def test_site_data_skips_empty_and_relative_entries(self):
        site = self.home / "shared"
        os.environ["XDG_DATA_DIRS"] = os.pathsep.join(("", "relative", str(site), ""))
        self.assertEqual(pd.site_data_dir("MyApp", multipath=True), str(site / "MyApp"))

    def test_multipath_rejects_ambiguous_path_separator(self):
        os.environ["XDG_DATA_DIRS"] = str(self.home / "shared")
        name = f"My{os.pathsep}App"
        self.assertEqual(pd.site_data_path(name), self.home / "shared" / name)
        with self.assertRaises(ValueError):
            pd.site_data_dir(name, multipath=True)

    def test_multipath_and_data_search_order(self):
        first, second = self.home / "first", self.home / "second"
        os.environ["XDG_DATA_DIRS"] = os.pathsep.join(map(str, (first, second, first)))
        dirs = pd.PlatformDirs("MyApp", multipath=True)
        sites = [first / "MyApp", second / "MyApp"]
        self.assertEqual(pd.site_data_dir("MyApp"), str(sites[0]))
        self.assertEqual(dirs.site_data_dir, os.pathsep.join(map(str, sites)))
        self.assertEqual(dirs.site_data_path, sites[0])
        self.assertEqual(list(dirs.iter_data_paths()), [dirs.user_data_path, *sites])


if __name__ == "__main__":
    unittest.main()
