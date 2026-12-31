"""离线测试当前项目的 tox 源码。运行 python3 -B -m unittest -v test_local。"""

import json
import shlex
import sys
import unittest
from contextlib import contextmanager, redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal
from unittest.mock import patch

from packaging.requirements import InvalidRequirement, Requirement

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "src" / "tox"


@contextmanager
def isolated_tox_imports():
    """隔离本地 tox 导入，退出时恢复示例改写的模块缓存。"""
    with patch.dict(sys.modules):
        for module_name in list(sys.modules):
            if module_name == "tox" or module_name.startswith("tox."):
                del sys.modules[module_name]
        yield


# 沿用本地示例的加载方式，跳过需要构建版本文件和 CLI 依赖的包初始化。
with isolated_tox_imports():
    for name, folder in (("tox", SOURCE), ("tox.execute", SOURCE / "execute")):
        spec = spec_from_file_location(name, folder / "__init__.py")
        sys.modules[name] = module_from_spec(spec)

    from tox.config.loader.replacer import MatchError, MatchExpression
    from tox.config.loader.section import Section
    from tox.config.loader.str_convert import StrConvert
    from tox.config.types import Command, EnvList
    from tox.execute.request import ExecuteRequest, StdinSource
    from tox.tox_env.errors import Fail
    from tox.tox_env.python.dependency_groups import resolve
    from tox.util.graph import stable_topological_sort


def load_example(name):
    spec = spec_from_file_location(name, ROOT / "examples_local" / f"{name}.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def example_output(module):
    with isolated_tox_imports(), redirect_stdout(StringIO()) as output:
        module.main()
    return output.getvalue()


ex05 = load_example("ex05_compose")
ex06 = load_example("ex06_options")


class TestConfig(unittest.TestCase):
    def test_env_list_preserves_first_occurrence(self):
        envs = EnvList(["py312", "docs", "py312", "py311"])
        self.assertEqual(list(envs), ["py312", "docs", "py311"])

    def test_empty_env_list(self):
        self.assertEqual(list(EnvList([])), [])

    def test_many_duplicate_environments(self):
        names = ["py312", "docs"] * 5000 + ["type"]
        self.assertEqual(list(EnvList(names)), ["py312", "docs", "type"])

    def test_section_round_trip(self):
        for key, prefix, name in [("tox", None, "tox"), ("testenv:py312", "testenv", "py312")]:
            with self.subTest(key=key):
                section = Section.from_key(key)
                self.assertEqual((section.prefix, section.name), (prefix, name))
                self.assertEqual(section.key, key)

    def test_boolean_values(self):
        self.assertIs(StrConvert.to_bool(" YES "), True)
        self.assertIs(StrConvert.to_bool("off"), False)
        with self.assertRaises(TypeError):
            StrConvert.to_bool("maybe")

    def test_blank_optional_boolean_is_unset(self):
        convert = StrConvert()
        for raw in ("", " \t\n"):
            with self.subTest(raw=raw):
                self.assertIsNone(convert.to(raw, bool | None, factory=None))
                self.assertIs(convert.to(raw, bool, factory=None), False)
        self.assertIs(convert.to("0", bool | None, factory=None), False)

    def test_blank_path_rejected(self):
        for raw in ("", "   ", "\t"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                StrConvert.to_path(raw)

    def test_mapping_preserves_empty_values_and_embedded_equals(self):
        raw = "EMPTY=\n\nEXPR = a=b"
        self.assertEqual(StrConvert().to(raw, dict[str, str], factory=None), {"EMPTY": "", "EXPR": "a=b"})

    def test_mapping_requires_separator(self):
        with self.assertRaisesRegex(TypeError, "key=value"):
            StrConvert().to("FIRST=1\nSECOND", dict[str, str], factory=None)

    def test_multiline_commands(self):
        text = 'pytest -k "fast or smoke"\n\npython -m unittest'
        commands = StrConvert().to(text, list[Command], factory=None)
        self.assertEqual(
            [cmd.args for cmd in commands],
            [["pytest", "-k", "fast or smoke"], ["python", "-m", "unittest"]],
        )

    def test_invalid_literal_reports_allowed_values(self):
        with self.assertRaisesRegex(ValueError, "xml must be one of.*ini.*json.*toml"):
            StrConvert().to("xml", Literal["ini", "json", "toml"], factory=None)

    def test_invalid_boolean_in_typed_mapping(self):
        with self.assertRaisesRegex(TypeError, "maybe.*cannot be transformed to bool"):
            StrConvert().to("first=yes\nsecond=maybe", dict[str, bool], factory=None)

    def test_command_list_rejects_invalid_middle_line(self):
        with self.assertRaisesRegex(ValueError, "parse '!' into a command failed"):
            StrConvert().to("python -V\n!\npytest", list[Command], factory=None)

    def test_missing_replacement_terminator(self):
        with self.assertRaisesRegex(MatchError, "remains unmatched"):
            MatchExpression.parse_and_split_to_terminator("posargs", terminator="}")


class TestCommand(unittest.TestCase):
    def test_plain_command(self):
        cmd = Command(["python", "-V"])
        self.assertEqual(cmd.shell, "python -V")
        self.assertFalse(cmd.ignore_exit_code)
        self.assertFalse(cmd.invert_exit_code)

    def test_exit_code_prefixes(self):
        for prefix, ignore, invert in [("-", True, False), ("!", False, True)]:
            with self.subTest(prefix=prefix):
                cmd = Command([prefix, "pytest", "-q"])
                self.assertEqual(cmd.args, ["pytest", "-q"])
                self.assertEqual(cmd.raw_args, [prefix, "pytest", "-q"])
                self.assertEqual((cmd.ignore_exit_code, cmd.invert_exit_code), (ignore, invert))

    def test_literal_dash(self):
        cmd = Command(["-", "example"], parse_dash=False)
        self.assertFalse(cmd.ignore_exit_code)
        self.assertEqual(cmd.args, ["-", "example"])

    def test_command_text_without_program_rejected(self):
        for raw in ("", " \t", "-", "!"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                StrConvert.to_command(raw)


class TestExecuteRequest(unittest.TestCase):
    def test_request_from_command(self):
        cmd = Command(["-", "python", "-m", "unittest"])
        request = ExecuteRequest(cmd.args, cwd=ROOT, env={}, stdin=StdinSource.OFF, run_id="test", capture=True)
        self.assertEqual(request.cmd, ["python", "-m", "unittest"])
        self.assertIs(request.stdin, StdinSource.OFF)
        self.assertTrue(request.capture)

    def test_empty_command_rejected(self):
        with self.assertRaisesRegex(ValueError, "empty command"):
            ExecuteRequest([], cwd=ROOT, env={}, stdin=StdinSource.OFF, run_id="empty")

    def test_allowlist_none_empty_and_wildcard(self):
        for allow, expected in [(None, None), ([], []), (["python"], ["python"]), (["python", "*"], None)]:
            with self.subTest(allow=allow):
                request = ExecuteRequest(
                    ["python"], cwd=ROOT, env={}, stdin=StdinSource.OFF, run_id="test", allow=allow
                )
                self.assertEqual(request.allow, expected)

    @unittest.skipIf(sys.platform == "win32", "shlex 使用 POSIX 引号规则")
    def test_shell_preserves_argument_boundaries(self):
        args = ["python", "-c", "", "分组 A", "a'b", "a&b"]
        request = ExecuteRequest(args, cwd=ROOT, env={}, stdin=StdinSource.OFF, run_id="quote")
        self.assertEqual(shlex.split(request.shell_cmd), args)


class TestDependencyGroups(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        (self.root / "pyproject.toml").write_text(
            "[dependency-groups]\n"
            "empty = []\n"
            'test = ["pytest>=8"]\n'
            'dev = [{include-group = "test"}, "mypy"]\n'
            'a = [{include-group = "b"}]\n'
            'b = [{include-group = "a"}]\n',
            encoding="utf-8",
        )

    def test_expand_and_merge_groups(self):
        self.assertEqual(resolve(self.root, {"dev"}), {Requirement("pytest>=8"), Requirement("mypy")})
        self.assertEqual(resolve(self.root, {"dev", "test"}), resolve(self.root, {"dev"}))

    def test_empty_group_and_empty_selection(self):
        self.assertEqual(resolve(self.root, set()), set())
        self.assertEqual(resolve(self.root, {"empty"}), set())
        self.assertEqual(resolve(self.root, {"empty", "test"}), {Requirement("pytest>=8")})

    def test_group_names_collide_after_normalization(self):
        (self.root / "pyproject.toml").write_text(
            "[dependency-groups]\nType_Check = []\ntype-check = []\n", encoding="utf-8"
        )
        with self.assertRaisesRegex(Fail, "Duplicate dependency group names"):
            resolve(self.root, {"type-check"})

    def test_invalid_toml(self):
        (self.root / "pyproject.toml").write_text("[dependency-groups]\ntest = [", encoding="utf-8")
        with self.assertRaisesRegex(Fail, "invalid pyproject"):
            resolve(self.root, {"test"})

    def test_unknown_group(self):
        with self.assertRaisesRegex(Fail, "missing.*not found"):
            resolve(self.root, {"missing"})

    def test_cyclic_includes(self):
        with self.assertRaisesRegex(Fail, "Cyclic dependency group"):
            resolve(self.root, {"a"})


class TestDependencyGroupErrors(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.project = self.root / "pyproject.toml"

    def test_missing_project_file(self):
        with self.assertRaisesRegex(Fail, r"no pyproject\.toml found"):
            resolve(self.root, {"test"})

    def test_missing_dependency_groups(self):
        self.project.write_text('[project]\nname = "demo"\n', encoding="utf-8")
        with self.assertRaisesRegex(Fail, "no dependency groups defined"):
            resolve(self.root, {"test"})

    def test_dependency_groups_must_be_table(self):
        self.project.write_text('dependency-groups = ["test"]\n', encoding="utf-8")
        with self.assertRaisesRegex(Fail, "dependency-groups is list instead of table"):
            resolve(self.root, {"test"})

    def test_group_must_be_list(self):
        self.project.write_text('[dependency-groups]\ntest = "pytest"\n', encoding="utf-8")
        with self.assertRaisesRegex(Fail, "'test' is not a list"):
            resolve(self.root, {"test"})

    def test_malformed_include(self):
        for item in ('{group = "dev"}', "{include-group = 123}", '{include-group = "dev", extra = true}'):
            with self.subTest(item=item):
                self.project.write_text(f"[dependency-groups]\ntest = [{item}]\n", encoding="utf-8")
                with self.assertRaisesRegex(Fail, "invalid dependency group item"):
                    resolve(self.root, {"test"})

    def test_missing_included_group(self):
        self.project.write_text('[dependency-groups]\ntest = [{include-group = "base"}]\n', encoding="utf-8")
        with self.assertRaisesRegex(Fail, "dependency group 'base' not found"):
            resolve(self.root, {"test"})

    def test_invalid_requirement_preserves_cause(self):
        self.project.write_text('[dependency-groups]\ntest = ["pytest>="]\n', encoding="utf-8")
        with self.assertRaisesRegex(Fail, "pytest>=.*not valid requirement") as caught:
            resolve(self.root, {"test"})
        self.assertIsInstance(caught.exception.__cause__, InvalidRequirement)

    def test_missing_project_extra(self):
        self.project.write_text(
            '[project]\nname = "demo"\n[dependency-groups]\ntest = ["demo[docs]"]\n', encoding="utf-8"
        )
        with self.assertRaisesRegex(Fail, "extra 'docs' not found"):
            resolve(self.root, {"test"})


class TestRunOrder(unittest.TestCase):
    def test_empty_graph(self):
        self.assertEqual(stable_topological_sort({}), [])

    def test_long_dependency_chain(self):
        names = [f"env{i}" for i in range(1200)]
        # 逆序声明，让排序必须沿依赖链找到起点。
        graph = {names[i]: {names[i - 1]} for i in range(len(names) - 1, 0, -1)}
        graph[names[0]] = set()
        self.assertEqual(stable_topological_sort(graph), names)

    def test_self_dependency(self):
        with self.assertRaisesRegex(ValueError, "docs"):
            stable_topological_sort({"docs": {"docs"}})

    def test_ready_environments_keep_declaration_order(self):
        graph = {"report": {"py312", "py311"}, "py312": set(), "py311": set()}
        self.assertEqual(stable_topological_sort(graph), ["py312", "py311", "report"])

    def test_dependency_cycle(self):
        with self.assertRaises(ValueError):
            stable_topological_sort({"docs": {"test"}, "test": {"docs"}})


class TestEx05Compose(unittest.TestCase):
    def test_default_plan_deduplicates_and_orders_environments(self):
        plan = json.loads(example_output(ex05))
        self.assertEqual(plan["selected"], ["report", "py312", "py311"])
        self.assertEqual(plan["order"], ["py312", "py311", "report"])

    def test_only_selected_dependencies_affect_order(self):
        ini = (
            "[tox]\nenv_list = report, py312, lint, docs\n"
            "[testenv:report]\ndepends = py*, lint, missing\n"
        )
        with patch.object(ex05, "INI", ini):
            plan = json.loads(example_output(ex05))
        self.assertEqual(plan["order"], ["py312", "lint", "report", "docs"])

    def test_wildcard_excludes_own_environment(self):
        ini = "[tox]\nenv_list = report, docs\n[testenv:report]\ndepends = *\n"
        with patch.object(ex05, "INI", ini):
            plan = json.loads(example_output(ex05))
        self.assertEqual(plan["order"], ["docs", "report"])

    def test_circular_dependencies_rejected(self):
        ini = "[tox]\nenv_list = a, b\n[testenv:a]\ndepends = b\n[testenv:b]\ndepends = a\n"
        with patch.object(ex05, "INI", ini), self.assertRaises(ValueError):
            example_output(ex05)


class TestEx06Options(unittest.TestCase):
    def test_prefix_previews(self):
        default, literal, inverted, preview = example_output(ex06).splitlines()
        args = ["pytest", "-k", "demo_case"]
        self.assertEqual(default.split()[2:], [*args, "ignore_exit_code=True"])
        self.assertEqual(literal.split()[2:], ["-", *args, "ignore_exit_code=False"])
        self.assertEqual(inverted.split()[2:], [*args, "invert_exit_code=True"])
        self.assertIn("*********", preview)
        self.assertNotIn("demo_case", preview)

    def test_mask_case_matches_only_the_whole_argument(self):
        self.assertEqual(ex06.mask_case("demo_case"), "*" * len("demo_case"))
        for arg in ("", "-k", "demo_case_extra", "demo_case or other", "DEMO_CASE"):
            with self.subTest(arg=arg):
                self.assertEqual(ex06.mask_case(arg), arg)

    def test_redaction_preserves_original_arguments(self):
        args = ["pytest", "-k", "demo_case", "demo_case_extra"]
        request = ExecuteRequest(
            args, cwd=ROOT, env={}, stdin=StdinSource.OFF, run_id="preview", redactors=(ex06.mask_case,)
        )
        self.assertEqual(request.redact_command(request.cmd), ["pytest", "-k", "*********", "demo_case_extra"])
        self.assertEqual(request.cmd, args)
        self.assertEqual(request.shell_cmd, "pytest -k demo_case demo_case_extra")


if __name__ == "__main__":
    unittest.main()
