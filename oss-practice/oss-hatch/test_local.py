"""Hatch 离线单元测试。运行 python3 -I -B -S test_local.py -v。"""

import json
import runpy
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

SRC = Path(__file__).resolve().parent / "src"
sys.path.insert(0, str(SRC))

from hatch.env.utils import ensure_valid_environment
from hatch.project.config import ProjectConfig
from hatch.project.core import Project
from hatch.project.env import apply_overrides
from hatch.project.sources import parse_source, parse_sources
from hatch.project.utils import parse_inline_script_metadata
from hatch.utils.runner import parse_matrix_variables, select_environments
from hatch.utils.toml import tomllib


def run_example(filename: str) -> str:
    """捕获示例的实际输出，并隔离示例对 sys.path 的修改。"""
    script = SRC.parent / "examples_local" / filename
    output = StringIO()
    with patch.object(sys, "path", sys.path.copy()), redirect_stdout(output):
        runpy.run_path(str(script), run_name="__main__")
    return output.getvalue()


class TestProject(unittest.TestCase):
    def test_canonical_name_collapses_separators(self):
        self.assertEqual(Project.canonicalize_name("My._-Demo__Lib"), "my-demo-lib")

    def test_new_project_name_accepts_spaces(self):
        self.assertEqual(Project.canonicalize_name("My Demo_Lib", strict=False), "my-demo-lib")

    def test_empty_project_name(self):
        self.assertEqual(Project.canonicalize_name(""), "")

    def test_long_run_of_mixed_separators(self):
        name = "A" + "._-" * 10_000 + "B"
        self.assertEqual(Project.canonicalize_name(name), "a-b")

    def test_missing_dependency_groups_default_to_empty(self):
        project = Project(SRC, config={}, locate=False)
        self.assertEqual(project.dependency_groups, {})

    def test_explicit_none_is_not_a_dependency_group_table(self):
        project = Project(SRC, config={"dependency-groups": None}, locate=False)
        with self.assertRaisesRegex(TypeError, "dependency-groups"):
            _ = project.dependency_groups

    def test_dependency_group_names_are_normalized(self):
        config = {"dependency-groups": {"Unit_Tests": ["pytest>=8"], "Lint": ["ruff"]}}
        project = Project(SRC, config=config, locate=False)
        self.assertEqual(project.dependency_groups, {"unit-tests": ["pytest>=8"], "lint": ["ruff"]})

    def test_duplicate_normalized_groups_are_rejected(self):
        config = {"dependency-groups": {"Unit_Tests": [], "unit-tests": []}}
        project = Project(SRC, config=config, locate=False)
        with self.assertRaisesRegex(ValueError, "unit-tests"):
            _ = project.dependency_groups


class TestScriptMetadata(unittest.TestCase):
    def test_read_inline_requirements(self):
        script = '''# /// script
# requires-python = ">=3.11"
# dependencies = ["demo-lib>=1"]
# ///
'''
        self.assertEqual(
            parse_inline_script_metadata(script),
            {"requires-python": ">=3.11", "dependencies": ["demo-lib>=1"]},
        )

    def test_script_without_metadata(self):
        self.assertIsNone(parse_inline_script_metadata("print('hello')"))

    def test_empty_script(self):
        self.assertIsNone(parse_inline_script_metadata(""))

    def test_metadata_block_without_content_lines_is_ignored(self):
        self.assertIsNone(parse_inline_script_metadata("# /// script\n# ///\n"))

    def test_blank_comment_in_metadata_returns_empty_mapping(self):
        self.assertEqual(parse_inline_script_metadata("# /// script\n#\n# ///\n"), {})

    def test_unclosed_metadata_block_is_ignored(self):
        self.assertIsNone(parse_inline_script_metadata("# /// script\n# dependencies = []\n"))

    def test_unclosed_dependency_array_raises_toml_error(self):
        script = '# /// script\n# dependencies = ["demo-lib"\n# ///\n'
        with self.assertRaises(tomllib.TOMLDecodeError):
            parse_inline_script_metadata(script)

    def test_adjacent_script_blocks_are_parsed_as_invalid_toml(self):
        block = "# /// script\n# dependencies = []\n# ///\n"
        with self.assertRaises(tomllib.TOMLDecodeError):
            parse_inline_script_metadata(block + block)

    def test_separated_script_blocks_are_rejected_as_duplicates(self):
        block = "# /// script\n# dependencies = []\n# ///\n"
        with self.assertRaisesRegex(ValueError, "Multiple inline metadata blocks"):
            parse_inline_script_metadata(block + "\n" + block)


class TestMatrixVariables(unittest.TestCase):
    def test_python_alias_and_multiple_values(self):
        variables = parse_matrix_variables(("py=3.11,3.12", "suite=unit"))
        self.assertEqual(variables, {"python": {"3.11", "3.12"}, "suite": {"unit"}})

    def test_empty_specs(self):
        self.assertEqual(parse_matrix_variables(()), {})

    def test_bare_variable_matches_empty_assignment(self):
        for spec in ("py", "py="):
            with self.subTest(spec=spec):
                self.assertEqual(parse_matrix_variables((spec,)), {"python": set()})

    def test_repeated_values_are_deduplicated(self):
        self.assertEqual(parse_matrix_variables(("py=3.11,3.11",)), {"python": {"3.11"}})

    def test_duplicate_alias_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "python"):
            parse_matrix_variables(("py=3.11", "python=3.12"))

    def test_duplicate_suite_reports_offending_variable(self):
        with self.assertRaises(ValueError) as error:
            parse_matrix_variables(("suite=unit", "suite=integration"))
        self.assertEqual(error.exception.args, ("suite",))


class TestEnvironmentSelection(unittest.TestCase):
    def setUp(self):
        self.environments = {
            "test.py3.12-unit": {"python": "3.12", "suite": "unit"},
            "test.py3.11-unit": {"python": "3.11", "suite": "unit"},
            "test.py3.12-integration": {"python": "3.12", "suite": "integration"},
            "test.docs": {"suite": "docs"},
        }

    def test_no_filters_preserve_order(self):
        self.assertEqual(select_environments(self.environments, {}, {}), list(self.environments))

    def test_empty_environment_matrix(self):
        self.assertEqual(select_environments({}, {"python": {"3.12"}}, {}), [])

    def test_excluding_bare_variable_keeps_environments_without_it(self):
        exclude = parse_matrix_variables(("py",))
        self.assertEqual(select_environments(self.environments, {}, exclude), ["test.docs"])

    def test_identical_include_and_exclude_select_nothing(self):
        filters = parse_matrix_variables(("suite=unit",))
        self.assertEqual(select_environments(self.environments, filters, filters), [])

    def test_all_inclusion_conditions_must_match(self):
        include = parse_matrix_variables(("py=3.12", "suite=unit"))
        self.assertEqual(select_environments(self.environments, include, {}), ["test.py3.12-unit"])

    def test_any_exclusion_overrides_inclusion(self):
        include = parse_matrix_variables(("py=3.11,3.12",))
        exclude = parse_matrix_variables(("py=3.11", "suite=integration"))
        self.assertEqual(select_environments(self.environments, include, exclude), ["test.py3.12-unit"])

    def test_empty_value_requires_variable_to_exist(self):
        include = parse_matrix_variables(("py=",))
        self.assertEqual(
            select_environments(self.environments, include, {}),
            ["test.py3.12-unit", "test.py3.11-unit", "test.py3.12-integration"],
        )

    def test_no_matching_version(self):
        include = parse_matrix_variables(("py=3.13",))
        self.assertEqual(select_environments(self.environments, include, {}), [])

    def test_misspelled_inclusion_variable_selects_nothing(self):
        include = parse_matrix_variables(("pyhton=3.12",))
        self.assertEqual(select_environments(self.environments, include, {}), [])


class TestScriptComposition(unittest.TestCase):
    def test_ex05_outputs_ordered_json_plan(self):
        plan = json.loads(run_example("ex05_compose.py"))
        self.assertEqual(plan["script"], "verify")
        self.assertEqual(
            plan["commands"],
            ["ruff check src", "ruff format --check src", "python -m unittest -v test_local"],
        )

    def test_nested_script_forwards_arguments_to_each_command(self):
        scripts = {"verify": "style src", "style": ["lint", "ruff format --check"], "lint": "ruff check"}
        config = ProjectConfig(SRC, {"scripts": scripts})
        self.assertEqual(config.scripts["verify"], ["ruff check src", "ruff format --check src"])

    def test_arguments_do_not_leak_between_references(self):
        scripts = {"test": "python -m unittest", "verify": ["test -v", "test -q", "test"]}
        config = ProjectConfig(SRC, {"scripts": scripts})
        self.assertEqual(
            config.scripts["verify"],
            ["python -m unittest -v", "python -m unittest -q", "python -m unittest"],
        )


class TestDependencyOverrides(unittest.TestCase):
    @staticmethod
    def dependencies_for(option: str, mode: str) -> list[str]:
        config = {"dependencies": ["pytest"]}
        apply_overrides(
            env_name="test",
            source="matrix",
            condition="mode",
            condition_value=mode,
            options={option: [{"value": "pytest-xdist", "if": ["parallel"]}]},
            new_config=config,
        )
        return config["dependencies"]

    def test_append_keeps_base_when_condition_fails(self):
        self.assertEqual(self.dependencies_for("dependencies", "serial"), ["pytest"])

    def test_append_keeps_base_before_matching_dependency(self):
        self.assertEqual(self.dependencies_for("dependencies", "parallel"), ["pytest", "pytest-xdist"])

    def test_replace_clears_base_when_condition_fails(self):
        self.assertEqual(self.dependencies_for("set-dependencies", "serial"), [])

    def test_replace_keeps_only_matching_dependency(self):
        self.assertEqual(self.dependencies_for("set-dependencies", "parallel"), ["pytest-xdist"])

    def test_ex06_compares_independent_configurations(self):
        lines = run_example("ex06_options.py").splitlines()
        self.assertEqual(
            lines,
            [
                "dependencies",
                "  serial -> ['pytest']",
                "  parallel -> ['pytest', 'pytest-xdist']",
                "set-dependencies",
                "  serial -> []",
                "  parallel -> ['pytest-xdist']",
            ],
        )


class TestProjectConfigErrors(unittest.TestCase):
    def test_script_name_with_spaces_is_rejected(self):
        config = ProjectConfig(SRC, {"scripts": {"run tests": "pytest"}})
        with self.assertRaisesRegex(ValueError, "run tests.*must not contain spaces"):
            _ = config.scripts

    def test_non_string_command_reports_script_and_position(self):
        config = ProjectConfig(SRC, {"scripts": {"check": ["ruff check", 42]}})
        with self.assertRaisesRegex(TypeError, r"Command #2.*tool\.hatch\.scripts\.check"):
            _ = config.scripts

    def test_circular_script_references_report_cycle(self):
        config = ProjectConfig(SRC, {"scripts": {"check": "lint", "lint": "check"}})
        with self.assertRaisesRegex(ValueError, "check -> lint -> check"):
            _ = config.scripts

    def test_environments_must_be_a_table(self):
        config = ProjectConfig(SRC, {"envs": ["test"]})
        with self.assertRaisesRegex(TypeError, r"tool\.hatch\.envs.*must be a table"):
            _ = config.envs

    def test_workspace_member_without_path_reports_position(self):
        workspace = {"members": ["packages/lib", {"features": ["test"]}]}
        with self.assertRaisesRegex(TypeError, "Member #2.*path"):
            ensure_valid_environment({"workspace": workspace})


class TestDependencySourceErrors(unittest.TestCase):
    def test_missing_source_kind(self):
        with self.assertRaisesRegex(ValueError, "demo.*must define exactly one"):
            parse_source("demo", {"editable": True})

    def test_conflicting_source_kinds(self):
        with self.assertRaisesRegex(ValueError, "demo.*only one.*path.*workspace"):
            parse_source("demo", {"path": "packages/demo", "workspace": True})

    def test_editable_rejects_string_instead_of_boolean(self):
        with self.assertRaisesRegex(TypeError, r"demo\.editable.*must be a boolean"):
            parse_source("demo", {"path": "packages/demo", "editable": "false"})

    def test_duplicate_source_names_after_normalization(self):
        with self.assertRaisesRegex(ValueError, "duplicate names.*demo-lib"):
            parse_sources({"Demo_Lib": "packages/a", "demo-lib": "packages/b"})


if __name__ == "__main__":
    unittest.main()
