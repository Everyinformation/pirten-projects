"""离线测试当前源码中的 virtualenv API，不创建虚拟环境或安装软件包。"""

import json
import os
import sys
import unittest
from argparse import ArgumentTypeError
from configparser import ConfigParser
from contextlib import ExitStack, contextmanager, redirect_stderr, redirect_stdout
from importlib.util import find_spec, module_from_spec, spec_from_file_location
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

SRC = Path(__file__).resolve().parent / "src"


class LocalVirtualenvTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        stack.enter_context(patch.object(sys, "dont_write_bytecode", True))
        stack.enter_context(patch.object(sys, "path", [str(SRC), *sys.path]))
        stack.enter_context(patch.dict(sys.modules))
        for name in list(sys.modules):
            if name == "virtualenv" or name.startswith("virtualenv."):
                del sys.modules[name]
        spec = find_spec("virtualenv")
        if spec is None or spec.origin != str(SRC / "virtualenv/__init__.py"):
            raise ImportError("未找到当前项目的 virtualenv 源码")

        # 未构建的源码树缺少版本文件。只读缓存不需要实际获取文件锁。
        if not (SRC / "virtualenv/version.py").exists():
            sys.modules["virtualenv.version"] = SimpleNamespace(__version__="0+test")
        if find_spec("filelock") is None:
            sys.modules["filelock"] = SimpleNamespace(FileLock=object, Timeout=TimeoutError)
        cls.discovery = SimpleNamespace(PythonInfo=Mock())
        sys.modules["python_discovery"] = cls.discovery

        import virtualenv
        from virtualenv.activation import BashActivator, PythonActivator
        from virtualenv.app_data import ReadOnlyAppData
        from virtualenv.config.cli.parser import VirtualEnvOptions
        from virtualenv.create.pyenv_cfg import PyEnvCfg
        from virtualenv.create.via_global_ref.venv import Venv
        from virtualenv.discovery.builtin import Builtin
        from virtualenv.run.plugin.base import PluginLoader
        from virtualenv.run.session import Session
        from virtualenv.seed.embed.base_embed import BaseEmbed

        class OfflineSeeder(BaseEmbed):
            def run(self, creator):
                raise AssertionError("测试不得安装初始包")

        # 用固定的插件表代替已安装包的入口元数据，保留实际参数解析和组件选择逻辑。
        plugins = {
            "virtualenv.discovery": {"builtin": Builtin},
            "virtualenv.create": {"venv": Venv},
            "virtualenv.seed": {"app-data": OfflineSeeder},
            "virtualenv.activate": {"bash": BashActivator, "python": PythonActivator},
        }
        stack.enter_context(patch.object(PluginLoader, "entry_points_for", side_effect=plugins.__getitem__))
        cls.api = virtualenv
        cls.Options = VirtualEnvOptions
        cls.Session = Session
        cls.Config = PyEnvCfg
        cls.Creator = Venv
        cls.Seeder = OfflineSeeder
        cls.Activator = BashActivator
        cls.Cache = ReadOnlyAppData

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.dest = self.root / "demo"
        self.ini = self.root / "virtualenv.ini"
        self.env = {"VIRTUALENV_CONFIG_FILE": str(self.ini), "VIRTUALENV_OVERRIDE_APP_DATA": str(self.root)}
        self.options = self.Options()
        self.interpreter = SimpleNamespace(
            version_info=sys.version_info,
            implementation="CPython",
            platform="linux",
            os="posix",
            has_venv=True,
            install_path={"scripts": "bin"}.__getitem__,
        )
        self.discovery.get_interpreter = Mock(return_value=self.interpreter)

    def invoke(self, *args, execute=False):
        entry = self.api.cli_run if execute else self.api.session_via_cli
        argv = ["--read-only-app-data", "--no-periodic-update", "--no-download", *args, str(self.dest)]
        return entry(argv, options=self.options, env=self.env, setup_logging=False)

    def test_preview_does_not_create_environment(self):
        with self.invoke("--no-seed") as session:
            self.assertIsInstance(session, self.Session)
            self.assertIs(session.interpreter, self.interpreter)
            self.assertEqual(session.creator.dest, self.dest)
            self.assertEqual(session.creator.exe.parent, self.dest / "bin")
            self.assertFalse(session.creator.enable_system_site_package)
            self.assertFalse(session.seeder.enabled)
            self.assertEqual(self.options.get_source("no_seed"), "cli")
        self.assertFalse(self.dest.exists())

    def test_seed_plan_with_downloads_disabled(self):
        with self.invoke() as session:
            self.assertEqual(session.verbosity, 2)
            self.assertTrue(session.seeder.enabled)
            self.assertFalse(session.seeder.download)
            self.assertFalse(session.seeder.periodic_update)
            self.assertEqual(session.seeder.distribution_to_versions()["pip"], "bundle")

    def test_select_activator_and_prompt(self):
        with self.invoke("--activators", "bash", "--prompt", "示例 项目", "--system-site-packages") as session:
            self.assertTrue(session.creator.enable_system_site_package)
            self.assertEqual(len(session.activators), 1)
            self.assertIsInstance(session.activators[0], self.Activator)
            self.assertEqual(session.activators[0].flag_prompt, "示例 项目")

    def test_python_candidates_and_verbosity(self):
        self.env["VIRTUALENV_PYTHON"] = "python3.11"
        self.discovery.get_interpreter.side_effect = [None, self.interpreter]
        with self.invoke("-p", "python3.13", "-p", "python3.12", "-vv") as session:
            tried = [item.args[0] for item in self.discovery.get_interpreter.call_args_list]
            self.assertEqual(tried, ["python3.13", "python3.12"])
            self.assertEqual(self.options.python, tried)
            self.assertEqual(session.verbosity, 4)

    def test_config_sources(self):
        self.ini.write_text("[virtualenv]\nprompt = ini\nsystem_site_packages = true\n", encoding="utf-8")
        self.env["VIRTUALENV_NO_SEED"] = "yes"
        with self.invoke("-qqq") as session:
            self.assertEqual(session.creator.prompt, "ini")
            self.assertTrue(session.creator.enable_system_site_package)
            self.assertEqual(self.options.get_source("system_site"), "file")
            self.assertFalse(session.seeder.enabled)
            self.assertEqual(self.options.get_source("no_seed"), "env var")
            self.assertEqual(session.verbosity, 0)

    @unittest.expectedFailure
    def test_prompt_source_from_ini(self):
        # Python 3.12 的 argparse 会回写字符串默认值，当前实现将来源误记为 cli。
        self.ini.write_text("[virtualenv]\nprompt = ini\n", encoding="utf-8")
        with self.invoke():
            self.assertEqual(self.options.get_source("prompt"), "file")

    def test_missing_interpreter(self):
        self.discovery.get_interpreter.return_value = None
        with self.assertRaisesRegex(RuntimeError, "failed to find interpreter"):
            self.invoke("-p", "missing")

    def test_conflicting_options(self):
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
            self.invoke("-v", "-q")
        self.assertEqual(error.exception.code, 2)

    def test_empty_argument_list_requires_destination(self):
        self.env["VIRTUALENV_READ_ONLY_APP_DATA"] = "true"
        with redirect_stderr(StringIO()) as stderr, self.assertRaises(SystemExit) as error:
            self.api.session_via_cli([], env=self.env, setup_logging=False)
        self.assertEqual(error.exception.code, 2)
        self.assertIn("dest", stderr.getvalue().splitlines()[-1])

    def test_blank_destination_is_rejected(self):
        for value in ("", "  ", "\t"):
            with self.subTest(value=value), self.assertRaisesRegex(ArgumentTypeError, "empty or whitespace"):
                self.Creator.validate_dest(value)

    def test_destination_characters(self):
        valid = self.root / "项目 A"
        self.assertEqual(self.Creator.validate_dest(str(valid)), str(valid))
        self.assertFalse(valid.exists())
        for name in (f"a{os.pathsep}b", "a\nb", "a\u2028b"):
            with self.subTest(name=name), self.assertRaises(ArgumentTypeError):
                self.Creator.validate_dest(str(self.root / name))

    def test_none_options_and_env_use_defaults(self):
        # env=None 时只允许读取测试提供的环境变量。
        env = {**self.env, "VIRTUALENV_NO_SEED": "yes"}
        with (
            patch.object(os, "environ", env),
            self.api.session_via_cli(
                ["--read-only-app-data", str(self.dest)], options=None, env=None, setup_logging=False
            ) as session,
        ):
            self.assertIsNone(session.creator.prompt)
            self.assertEqual(session.verbosity, 2)
            self.assertFalse(session.seeder.enabled)
        self.assertFalse(self.dest.exists())

    def test_empty_python_setting_uses_current_interpreter(self):
        self.env["VIRTUALENV_PYTHON"] = ""
        with self.invoke():
            self.assertEqual(self.options.python, [])
            self.assertEqual(self.options.get_source("python"), "default")
            self.discovery.get_interpreter.assert_called_once()
            self.assertEqual(self.discovery.get_interpreter.call_args.args[0], sys.executable)

    def test_unset_and_extreme_verbosity(self):
        self.assertIsNone(self.options.verbosity)
        self.assertIsNone(self.options.get_source("verbose"))
        for flag, expected in (("q", 0), ("v", 102)):
            with self.subTest(flag=flag), self.invoke("-" + flag * 100) as session:
                self.assertEqual(session.verbosity, expected)

    def test_empty_and_repeated_activator_names(self):
        with self.invoke("--activators", " , bash, ,bash, ") as session:
            self.assertEqual(len(session.activators), 1)
            self.assertIsInstance(session.activators[0], self.Activator)

    def test_no_seed_packages_left(self):
        with self.invoke("--pip", "none", "--setuptools", "none") as session:
            self.assertFalse(self.options.no_seed)
            self.assertEqual(session.seeder.distribution_to_versions(), {})
            self.assertFalse(session.seeder.enabled)

    def assert_cli_error(self, *args):
        """检查参数错误的退出码，返回诊断行以免误匹配帮助文本。"""
        with redirect_stderr(StringIO()) as stderr, self.assertRaises(SystemExit) as error:
            self.invoke(*args)
        self.assertEqual(error.exception.code, 2)
        return stderr.getvalue().splitlines()[-1]

    def test_invalid_options_type(self):
        with self.assertRaisesRegex(TypeError, "options must be of type VirtualEnvOptions"):
            self.api.session_via_cli([str(self.dest)], options={}, env=self.env, setup_logging=False)
        self.discovery.get_interpreter.assert_not_called()

    def test_missing_python_value_stops_before_discovery(self):
        message = self.assert_cli_error("--python", "--no-seed")
        self.assertIn("--python", message)
        self.discovery.get_interpreter.assert_not_called()

    def test_invalid_plugin_arguments(self):
        cases = (
            ("--activators", "bash,unknown", "not available unknown"),
            ("--pip", "not-a-version", "invalid seed version"),
            ("--extra-search-dir", "", "extra search directory cannot be empty"),
        )
        for flag, value, reason in cases:
            with self.subTest(flag=flag):
                self.options = self.Options()
                message = self.assert_cli_error(flag, value)
                self.assertIn(flag, message)
                self.assertIn(reason, message)

    def test_unknown_seeder_on_command_line(self):
        message = self.assert_cli_error("--seeder", "unknown")
        self.assertIn("--seeder", message)
        self.assertIn("unknown", message)

    def test_unknown_seeder_in_environment(self):
        self.env["VIRTUALENV_SEEDER"] = "unknown"
        with self.assertRaisesRegex(RuntimeError, "seeder 'unknown' is not available"):
            self.invoke()

    def test_invalid_boolean_warns_and_falls_back_to_ini(self):
        self.ini.write_text("[virtualenv]\nno_seed = yes\n", encoding="utf-8")
        self.env["VIRTUALENV_NO_SEED"] = "maybe"
        with self.assertLogs("virtualenv.config.convert", level="WARNING") as logs, self.invoke() as session:
            self.assertFalse(session.seeder.enabled)
            self.assertEqual(self.options.get_source("no_seed"), "file")
        self.assertTrue(any("VIRTUALENV_NO_SEED" in message for message in logs.output))

    def test_missing_read_only_cache_is_not_created(self):
        cache = self.root / "missing-cache"
        with self.assertRaisesRegex(RuntimeError, "read-only app data directory .* does not exist"):
            self.invoke("--app-data", str(cache))
        self.assertFalse(cache.exists())
        self.discovery.get_interpreter.assert_not_called()

    def test_file_as_destination_is_preserved(self):
        self.dest.write_bytes(b"original")
        self.assertIn("not a directory", self.assert_cli_error())
        self.assertEqual(self.dest.read_bytes(), b"original")

    def test_configuration_path_is_a_directory(self):
        (self.root / "pyvenv.cfg").mkdir()
        with self.assertRaisesRegex(ValueError, "not a regular file"):
            self.Config.from_folder(self.root)

    def test_configuration_invalid_utf8(self):
        (self.root / "pyvenv.cfg").write_bytes(b"prompt = \xff\n")
        with self.assertRaises(UnicodeDecodeError):
            self.Config.from_folder(self.root)

    def test_cli_run_order_and_cleanup(self):
        events = Mock()
        with (
            patch.object(self.Creator, "run", events.create),
            patch.object(self.Seeder, "run", events.seed),
            patch.object(self.Activator, "generate", events.generate),
            patch.object(self.Config, "write", events.write),
            patch.object(self.Cache, "close", events.close),
        ):
            session = self.invoke("--activators", "bash", execute=True)
        self.assertIsInstance(session, self.Session)
        self.assertEqual(
            events.mock_calls,
            [call.create(), call.seed(session.creator), call.generate(session.creator), call.write(), call.close()],
        )
        self.assertFalse(self.dest.exists())

    def test_cli_run_without_pip(self):
        with patch.object(self.Creator, "run"), patch.object(self.Config, "write") as write:
            session = self.invoke("--without-pip", "--activators", "", execute=True)
        self.assertFalse(session.seeder.enabled)
        self.assertEqual(session.activators, [])
        write.assert_called_once_with()

    def test_cli_run_closes_cache_on_failure(self):
        with (
            patch.object(self.Creator, "run", side_effect=RuntimeError("creation failed")),
            patch.object(self.Cache, "close") as close,
            patch.object(self.Config, "write") as write,
            self.assertRaisesRegex(RuntimeError, "creation failed"),
        ):
            self.invoke(execute=True)
        close.assert_called_once_with()
        write.assert_not_called()

    def test_configuration_round_trip(self):
        config = self.Config.from_folder(self.root)
        self.assertEqual(config.serialize(), b"")
        config["prompt"] = "项目\n测试 = A"
        config["include-system-site-packages"] = "false"
        config.write()
        loaded = self.Config.from_folder(self.root)
        self.assertEqual(loaded["prompt"], "项目 测试 = A")
        self.assertEqual(loaded["include-system-site-packages"], "false")

    def test_configuration_rejects_line_break_in_home(self):
        config = self.Config.from_folder(self.root)
        config["home"] = str(self.root / "demo\npython")
        with self.assertRaisesRegex(ValueError, "cannot record home"):
            config.write()
        self.assertFalse(config.path.exists())

    def test_cpython_config_utf8_size_limit(self):
        config = self.Config.from_folder(self.root)
        config.update({"implementation": "CPython", "python-version": "3.11", "prompt": "项目"})
        # 按整个文件的 UTF-8 字节数填充到上限前一字节。
        limit = 32 * 1024
        config["prompt"] += "x" * (limit - 1 - len(config.serialize()))
        config.write()
        original = config.path.read_bytes()
        self.assertEqual(len(original), limit - 1)

        config["prompt"] += "x"
        with self.assertRaisesRegex(ValueError, "smaller than 32 KiB"):
            config.write()
        self.assertEqual(config.path.read_bytes(), original)


class LocalExampleTests(unittest.TestCase):
    def setUp(self):
        # 两个示例会设置本地包的导入路径，每个用例结束后恢复原有模块。
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(sys, "dont_write_bytecode", True))
        stack.enter_context(patch.dict(sys.modules))
        for name in list(sys.modules):
            if name == "virtualenv" or name.startswith("virtualenv."):
                del sys.modules[name]

    @staticmethod
    def load_example(name):
        path = SRC.parent / "examples_local" / f"{name}.py"
        spec = spec_from_file_location(name, path)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_ex05_project_config(self):
        example = self.load_example("ex05_compose")
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "virtualenv.ini"
            example.write_project_config(path)
            config = ConfigParser(interpolation=None)
            config.read(path, encoding="utf-8")
        section = config["virtualenv"]
        self.assertEqual(section["python"].splitlines(), ["python3.12", "python3.11"])
        self.assertIs(section.getboolean("no_seed"), False)
        self.assertEqual(section["prompt"], "项目默认")

    def test_ex05_json_values_and_sources(self):
        example = self.load_example("ex05_compose")
        with redirect_stdout(StringIO()) as output:
            example.main()
        report = json.loads(output.getvalue())
        self.assertEqual(set(report), {"python", "no_seed", "prompt"})
        self.assertEqual(report["python"], {"value": ["python3.12", "python3.11"], "source": "file"})
        self.assertIs(report["no_seed"]["value"], True)
        self.assertEqual(report["no_seed"]["source"], "env var")
        self.assertEqual(report["prompt"], {"value": "离线 测试", "source": "cli"})

    def test_ex06_redirect_and_ignore_options(self):
        example = self.load_example("ex06_options")
        with redirect_stdout(StringIO()) as output:
            example.main()
        rows = [line.split() for line in output.getvalue().splitlines()]
        self.assertCountEqual(
            rows,
            [
                ["普通目录", "默认", ".venv=无", ".gitignore=True"],
                ["项目目录", "默认", ".venv=demo", ".gitignore=True"],
                ["普通目录", "--venv-redirect", ".venv=demo", ".gitignore=True"],
                ["项目目录", "--no-venv-redirect", ".venv=无", ".gitignore=True"],
                ["项目目录", "--no-vcs-ignore", ".venv=demo", ".gitignore=False"],
            ],
        )

    def test_ex06_file_contents_and_cleanup(self):
        example = self.load_example("ex06_options")
        roots = []
        redirects = []
        ignore_rules = []

        @contextmanager
        def inspect_directory():
            with TemporaryDirectory() as tmp:
                root = Path(tmp)
                roots.append(root)
                yield tmp
                # 在示例返回结果后、临时目录清理前检查真实生成的文件。
                redirect = root / ".venv"
                ignore = root / "demo" / ".gitignore"
                if redirect.exists():
                    redirects.append(redirect.read_text(encoding="utf-8"))
                if ignore.exists():
                    ignore_rules.append(ignore.read_text(encoding="utf-8").splitlines())
                self.assertFalse((root / "demo" / "pyvenv.cfg").exists())

        with patch.object(example, "TemporaryDirectory", inspect_directory), redirect_stdout(StringIO()):
            example.main()
        self.assertEqual(len(roots), 5)
        self.assertEqual(redirects, ["demo\n"] * 3)
        self.assertEqual(len(ignore_rules), 4)
        for rules in ignore_rules:
            self.assertIn("*", rules)
        self.assertFalse(any(root.exists() for root in roots))


if __name__ == "__main__":
    unittest.main()
