"""检查目录路径、AppDirs 属性以及 XDG 和文件读写示例。"""

import os
import sys
import unittest
from contextlib import ExitStack, contextmanager, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import appdirs

# 两个示例导入时都会修改 sys.path，将改动限制在导入期间。
with patch.object(sys, "path", sys.path.copy()):
    from examples_local import ex05_xdg, ex06_ensure


APPNAME = "MyApp"


class UserDirectoryTests(unittest.TestCase):
    def assert_user_path(self, path):
        self.assertIsInstance(path, str)
        self.assertTrue(path)
        self.assertIn(APPNAME, Path(path).parts)

    def test_user_data_dir(self):
        self.assert_user_path(appdirs.user_data_dir(APPNAME))

    def test_user_config_dir(self):
        self.assert_user_path(appdirs.user_config_dir(APPNAME))

    def test_user_cache_dir(self):
        self.assert_user_path(appdirs.user_cache_dir(APPNAME))

    def test_user_state_dir(self):
        self.assert_user_path(appdirs.user_state_dir(APPNAME))

    def test_user_log_dir(self):
        self.assert_user_path(appdirs.user_log_dir(APPNAME))


@patch.dict(os.environ, {"HOME": "/tmp/appdirs-demo-home"}, clear=True)
class AdditionalDirectoryTests(unittest.TestCase):
    def assert_absolute_dir(self, value):
        # 目录可能尚未创建，只检查返回的路径。
        self.assertIsInstance(value, str)
        self.assertTrue(value.strip())
        self.assertTrue(Path(value).is_absolute(), value)

    @unittest.skipUnless(
        hasattr(appdirs, "user_documents_dir"), "当前版本未提供 user_documents_dir"
    )
    def test_user_documents_dir(self):
        self.assert_absolute_dir(appdirs.user_documents_dir())

    @unittest.skipUnless(
        hasattr(appdirs, "user_downloads_dir"), "当前版本未提供 user_downloads_dir"
    )
    def test_user_downloads_dir(self):
        self.assert_absolute_dir(appdirs.user_downloads_dir())

    def test_user_state_dir(self):
        path = appdirs.user_state_dir(APPNAME)
        self.assert_absolute_dir(path)
        self.assertEqual(Path(path).name, APPNAME)

    def test_user_log_dir_without_suffix(self):
        path = appdirs.user_log_dir(APPNAME, opinion=False)
        self.assert_absolute_dir(path)
        self.assertEqual(Path(path).name, APPNAME)

    def assert_site_dirs(self, get_dir):
        paths = get_dir(APPNAME, multipath=True).split(os.pathsep)
        self.assertEqual(get_dir(APPNAME), paths[0])
        for path in paths:
            with self.subTest(path=path):
                self.assert_absolute_dir(path)
                self.assertEqual(Path(path).name, APPNAME)

    def test_site_data_dir(self):
        self.assert_site_dirs(appdirs.site_data_dir)

    def test_site_config_dir(self):
        self.assert_site_dirs(appdirs.site_config_dir)


class AppDirsTests(unittest.TestCase):
    def setUp(self):
        self.options = dict(appname=APPNAME, appauthor="MyCompany", version="1.0")
        self.dirs = appdirs.AppDirs(**self.options, multipath=True)

    def test_user_data_dir(self):
        self.assertEqual(self.dirs.user_data_dir, appdirs.user_data_dir(**self.options))

    def test_user_config_dir(self):
        self.assertEqual(self.dirs.user_config_dir, appdirs.user_config_dir(**self.options))

    def test_user_cache_dir(self):
        self.assertEqual(self.dirs.user_cache_dir, appdirs.user_cache_dir(**self.options))

    def test_user_state_dir(self):
        self.assertEqual(self.dirs.user_state_dir, appdirs.user_state_dir(**self.options))

    def test_user_log_dir(self):
        self.assertEqual(self.dirs.user_log_dir, appdirs.user_log_dir(**self.options))

    def test_site_data_dir(self):
        expected = appdirs.site_data_dir(**self.options, multipath=True)
        self.assertEqual(self.dirs.site_data_dir, expected)

    def test_site_config_dir(self):
        expected = appdirs.site_config_dir(**self.options, multipath=True)
        self.assertEqual(self.dirs.site_config_dir, expected)


class DirectoryParameterTests(unittest.TestCase):
    # 日志目录的版本位置和空应用名行为随平台变化，单独测试。
    non_log_dirs = (
        appdirs.user_data_dir,
        appdirs.user_config_dir,
        appdirs.user_cache_dir,
        appdirs.user_state_dir,
        appdirs.site_data_dir,
        appdirs.site_config_dir,
    )

    def test_none_appname_returns_base_dir(self):
        for get_dir in self.non_log_dirs:
            with self.subTest(function=get_dir.__name__):
                base = get_dir(appname=None)
                self.assertIsInstance(base, str)
                self.assertTrue(base)
                expected = Path(base) / APPNAME
                if appdirs.system == "win32" and get_dir is appdirs.user_cache_dir:
                    expected /= "Cache"
                self.assertEqual(Path(get_dir(APPNAME, appauthor=False)), expected)

    def test_version_ignored_without_appname(self):
        for get_dir in self.non_log_dirs:
            with self.subTest(function=get_dir.__name__):
                self.assertEqual(get_dir(appname=None, version="2.0"), get_dir(None))

    def test_log_dir_without_appname(self):
        if appdirs.system == "darwin":
            # 此版本在 macOS 上直接将 None 传给 os.path.join。
            with self.assertRaises(TypeError):
                appdirs.user_log_dir(appname=None)
            return
        if appdirs.system == "win32":
            expected = Path(appdirs.user_data_dir()) / "Logs"
        else:
            expected = Path(appdirs.user_cache_dir()) / "log"
        for version in (None, "2.0"):
            with self.subTest(version=version):
                path = appdirs.user_log_dir(appname=None, version=version)
                self.assertEqual(Path(path), expected)

    def test_version_appended_to_directory(self):
        for get_dir in self.non_log_dirs:
            with self.subTest(function=get_dir.__name__):
                expected = Path(get_dir(APPNAME)) / "2.0"
                self.assertEqual(Path(get_dir(APPNAME, version="2.0")), expected)

    def test_log_dir_version_position(self):
        base = Path(appdirs.user_log_dir(APPNAME))
        if appdirs.system == "darwin":
            expected = base / "2.0"
        else:
            expected = base.parent / "2.0" / base.name
        self.assertEqual(Path(appdirs.user_log_dir(APPNAME, version="2.0")), expected)

    @unittest.skipIf(appdirs.system == "win32", "Windows 支持漫游目录")
    def test_roaming_ignored_outside_windows(self):
        for get_dir in (
            appdirs.user_data_dir,
            appdirs.user_config_dir,
            appdirs.user_state_dir,
        ):
            with self.subTest(function=get_dir.__name__):
                default = get_dir(APPNAME)
                self.assertEqual(get_dir(APPNAME, roaming=False), default)
                self.assertEqual(get_dir(APPNAME, roaming=True), default)


@unittest.skipUnless(appdirs.system.startswith("linux"), "仅验证 Linux 的 XDG 路径")
@patch.dict(os.environ, {"HOME": "/tmp/appdirs-demo-home"}, clear=True)
class LinuxXDGTests(unittest.TestCase):
    # 每个测试从仅设置 HOME 的环境开始，结束后自动恢复原环境。
    def test_xdg_data_home(self):
        os.environ["XDG_DATA_HOME"] = "/tmp/xdg/data"
        self.assertEqual(appdirs.user_data_dir(APPNAME), f"/tmp/xdg/data/{APPNAME}")

    def test_xdg_config_home(self):
        os.environ["XDG_CONFIG_HOME"] = "/tmp/xdg/config"
        self.assertEqual(appdirs.user_config_dir(APPNAME), f"/tmp/xdg/config/{APPNAME}")

    def test_xdg_cache_home(self):
        os.environ["XDG_CACHE_HOME"] = "/tmp/xdg/cache"
        self.assertEqual(appdirs.user_cache_dir(APPNAME), f"/tmp/xdg/cache/{APPNAME}")
        self.assertEqual(appdirs.user_log_dir(APPNAME), f"/tmp/xdg/cache/{APPNAME}/log")

    def test_xdg_state_home(self):
        os.environ["XDG_STATE_HOME"] = "/tmp/xdg/state"
        self.assertEqual(appdirs.user_state_dir(APPNAME), f"/tmp/xdg/state/{APPNAME}")

    def test_xdg_data_dirs(self):
        os.environ["XDG_DATA_DIRS"] = "/opt/demo/share:/srv/share"
        self.assertEqual(appdirs.site_data_dir(APPNAME), f"/opt/demo/share/{APPNAME}")
        self.assertEqual(
            appdirs.site_data_dir(APPNAME, multipath=True),
            f"/opt/demo/share/{APPNAME}:/srv/share/{APPNAME}",
        )

    def test_xdg_config_dirs(self):
        os.environ["XDG_CONFIG_DIRS"] = "/opt/demo/xdg:/srv/xdg"
        self.assertEqual(appdirs.site_config_dir(APPNAME), f"/opt/demo/xdg/{APPNAME}")
        self.assertEqual(
            appdirs.site_config_dir(APPNAME, multipath=True),
            f"/opt/demo/xdg/{APPNAME}:/srv/xdg/{APPNAME}",
        )

    def test_unset_xdg_user_dirs(self):
        home = os.environ["HOME"]
        for get_dir, relative in (
            (appdirs.user_data_dir, ".local/share"),
            (appdirs.user_config_dir, ".config"),
            (appdirs.user_cache_dir, ".cache"),
            (appdirs.user_state_dir, ".local/state"),
        ):
            with self.subTest(function=get_dir.__name__):
                self.assertEqual(get_dir(APPNAME), f"{home}/{relative}/{APPNAME}")

    def test_unset_xdg_site_dirs(self):
        self.assertEqual(
            appdirs.site_data_dir(APPNAME, multipath=True),
            f"/usr/local/share/{APPNAME}:/usr/share/{APPNAME}",
        )
        self.assertEqual(appdirs.site_config_dir(APPNAME), f"/etc/xdg/{APPNAME}")


@unittest.skipUnless(appdirs.system.startswith("linux"), "示例使用 Linux XDG 路径")
class LocalExampleTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(TemporaryDirectory())).resolve()
        self.env = {"HOME": str(self.root), "XDG_DATA_HOME": str(self.root / "old")}
        stack.enter_context(patch.dict(os.environ, self.env, clear=True))
        self.output = stack.enter_context(redirect_stdout(StringIO()))

    def test_ex05_xdg_changes_and_restores_environment(self):
        ex05_xdg.main()
        self.assertEqual(dict(os.environ), self.env)
        home = "/tmp/appdirs-demo-home"
        expected = {
            "user_data_dir": (f"{home}/.local/share/MyApp", "/tmp/xdg/data/MyApp"),
            "user_config_dir": (f"{home}/.config/MyApp", "/tmp/xdg/config/MyApp"),
            "user_cache_dir": (f"{home}/.cache/MyApp", "/tmp/xdg/cache/MyApp"),
            "user_state_dir": (f"{home}/.local/state/MyApp", "/tmp/xdg/state/MyApp"),
            "user_log_dir": (f"{home}/.cache/MyApp/log", "/tmp/xdg/cache/MyApp/log"),
            "site_data_dir": (
                "/usr/local/share/MyApp:/usr/share/MyApp",
                "/opt/demo/share/MyApp:/srv/share/MyApp",
            ),
            "site_config_dir": ("/etc/xdg/MyApp", "/opt/demo/xdg/MyApp:/srv/xdg/MyApp"),
        }
        lines = self.output.getvalue().splitlines()
        for name, (before, after) in expected.items():
            with self.subTest(directory=name):
                paths = [line for line in lines if line.startswith(f"{name}: ")]
                self.assertEqual(paths, [f"{name}: {before}", f"{name}: {after}"])

    def test_ex06_writes_and_cleans_up(self):
        # 在示例退出临时目录之前读取真实文件，退出之后再确认清理结果。
        contents = []

        @contextmanager
        def inspect_directory(**kwargs):
            with TemporaryDirectory(dir=self.root, **kwargs) as tmp:
                yield tmp
                file_path = Path(tmp) / "data" / APPNAME / "hello.txt"
                contents.append(file_path.read_text(encoding="utf-8"))

        with patch.object(ex06_ensure, "TemporaryDirectory", inspect_directory):
            ex06_ensure.main()
        self.assertEqual(contents, ["Hello, MyApp!"])
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertEqual(dict(os.environ), self.env)

    def test_ex06_accepts_existing_directory_but_not_existing_file(self):
        tmp = TemporaryDirectory(dir=self.root)
        self.addCleanup(tmp.cleanup)
        file_path = Path(tmp.name) / "data" / APPNAME / "hello.txt"
        file_path.parent.mkdir(parents=True)
        file_path.write_text("existing", encoding="utf-8")
        with patch.object(ex06_ensure, "TemporaryDirectory", return_value=tmp):
            with self.assertRaises(FileExistsError) as error:
                ex06_ensure.main()
        # 目录已存在时应继续执行，直到独占创建同名文件才报错。
        self.assertEqual(Path(error.exception.filename), file_path)
        self.assertFalse(Path(tmp.name).exists())
        self.assertEqual(dict(os.environ), self.env)

    def test_ex06_rejects_path_outside_its_directory(self):
        outside = self.root / "outside"
        with patch.object(appdirs, "user_data_dir", return_value=str(outside)):
            with self.assertRaises(ValueError):
                ex06_ensure.main()
        self.assertFalse(outside.exists())
        self.assertEqual(dict(os.environ), self.env)


if __name__ == "__main__":
    unittest.main()
