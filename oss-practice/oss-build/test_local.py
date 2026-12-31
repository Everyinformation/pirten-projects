"""Local unittest coverage for the public build API."""

from __future__ import annotations

import contextlib
import contextvars
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPOSITORY_ROOT / 'src'))

from build import (  # noqa: E402
    BuildBackendException,
    BuildException,
    BuildSystemTableValidationError,
    ProjectBuilder,
    check_dependency,
)
from build.env import DefaultIsolatedEnv  # noqa: E402
from build.util import project_wheel_metadata  # noqa: E402
from pyproject_hooks import quiet_subprocess_runner  # noqa: E402
from examples_local import ex05_compose, ex06_options  # noqa: E402


class BuildLocalTests(unittest.TestCase):
    def copied_fixture(self, name: str) -> Path:
        temporary_directory = tempfile.TemporaryDirectory(prefix='build-test-')
        self.addCleanup(temporary_directory.cleanup)
        project_directory = Path(temporary_directory.name) / 'project'
        shutil.copytree(REPOSITORY_ROOT / 'tests' / 'packages' / name, project_directory)
        return project_directory

    def test_project_builder_builds_wheel_and_checks_dependencies(self) -> None:
        project_directory = self.copied_fixture('test-setuptools')
        output_directory = project_directory.parent / 'dist'

        builder = ProjectBuilder(project_directory, runner=quiet_subprocess_runner)

        self.assertEqual(builder.build_system_requires, {'setuptools >= 42.0.0'})
        self.assertEqual(builder.check_dependencies('wheel'), set())

        artifact = Path(builder.build('wheel', output_directory))
        self.assertEqual(artifact.name, 'test_setuptools-1.0.0-py3-none-any.whl')
        self.assertTrue(artifact.is_file())

    def test_metadata_path_falls_back_to_wheel(self) -> None:
        project_directory = self.copied_fixture('test-no-prepare')
        output_directory = project_directory.parent / 'metadata'

        builder = ProjectBuilder(project_directory, runner=quiet_subprocess_runner)
        metadata_directory = Path(builder.metadata_path(output_directory))

        self.assertEqual(metadata_directory.name, 'test_no_prepare-1.0.0.dist-info')
        metadata = (metadata_directory / 'METADATA').read_text(encoding='utf-8')
        self.assertIn('Name: test-no-prepare', metadata)
        self.assertIn('Version: 1.0.0', metadata)

    def test_project_wheel_metadata_without_isolation(self) -> None:
        project_directory = self.copied_fixture('test-no-prepare')

        metadata = project_wheel_metadata(
            project_directory,
            isolated=False,
            runner=quiet_subprocess_runner,
        )

        self.assertEqual(metadata['Name'], 'test-no-prepare')
        self.assertEqual(metadata['Version'], '1.0.0')

    def test_isolated_environment_builder(self) -> None:
        project_directory = self.copied_fixture('test-no-prepare')
        output_directory = project_directory.parent / 'dist'

        with DefaultIsolatedEnv() as environment:
            builder = ProjectBuilder.from_isolated_env(
                environment,
                project_directory,
                runner=quiet_subprocess_runner,
            )
            environment.install(builder.build_system_requires)
            artifact = Path(builder.build('wheel', output_directory))

            self.assertEqual(builder.python_executable, environment.python_executable)
            self.assertTrue(artifact.is_file())

    def test_check_dependency_reports_missing_requirement(self) -> None:
        requirement = 'definitely-not-installed-for-build-example>=1'

        self.assertEqual(list(check_dependency(requirement)), [(requirement,)])

    def test_empty_requirements_and_none_config_settings(self) -> None:
        project_directory = self.copied_fixture('test-no-prepare')
        builder = ProjectBuilder(project_directory, runner=quiet_subprocess_runner)

        self.assertEqual(builder.build_system_requires, set())
        self.assertEqual(builder.get_requires_for_build('wheel', None), set())
        DefaultIsolatedEnv().install([])

    def test_dependency_marker_can_skip_requirement(self) -> None:
        requirement = "definitely-not-installed-for-build-example>=1; python_version < '0'"

        self.assertEqual(list(check_dependency(requirement)), [])

    def test_large_config_setting_is_accepted(self) -> None:
        project_directory = self.copied_fixture('test-no-prepare')
        output_directory = project_directory.parent / 'dist'
        builder = ProjectBuilder(project_directory, runner=quiet_subprocess_runner)

        artifact = Path(
            builder.build(
                'wheel',
                output_directory,
                config_settings={'large-value': 'x' * 4096},
            )
        )

        self.assertTrue(artifact.is_file())

    def test_empty_directory_source_is_rejected(self) -> None:
        temporary_directory = tempfile.TemporaryDirectory(prefix='build-test-')
        self.addCleanup(temporary_directory.cleanup)

        with self.assertRaises(BuildException):
            ProjectBuilder(temporary_directory.name)

    def test_invalid_requirement_is_rejected(self) -> None:
        with self.assertRaises(BuildException):
            DefaultIsolatedEnv().install(['this is not a requirement'])

    def test_malformed_toml_is_rejected(self) -> None:
        temporary_directory = tempfile.TemporaryDirectory(prefix='build-test-')
        self.addCleanup(temporary_directory.cleanup)
        project_directory = Path(temporary_directory.name)
        (project_directory / 'pyproject.toml').write_text('[build-system\n', encoding='utf-8')

        with self.assertRaises(BuildException):
            ProjectBuilder(project_directory)

    def test_missing_backend_path_is_rejected(self) -> None:
        temporary_directory = tempfile.TemporaryDirectory(prefix='build-test-')
        self.addCleanup(temporary_directory.cleanup)
        project_directory = Path(temporary_directory.name)
        (project_directory / 'pyproject.toml').write_text(
            '[build-system]\nrequires = []\nbuild-backend = "backend"\nbackend-path = ["missing"]\n',
            encoding='utf-8',
        )

        with self.assertRaises(BuildSystemTableValidationError):
            ProjectBuilder(project_directory)

    def test_missing_backend_is_wrapped(self) -> None:
        project_directory = self.copied_fixture('test-bad-backend')
        builder = ProjectBuilder(project_directory, runner=quiet_subprocess_runner)

        with self.assertRaises(BuildBackendException):
            builder.get_requires_for_build('wheel')

    def test_output_file_is_rejected_as_directory(self) -> None:
        project_directory = self.copied_fixture('test-no-prepare')
        output_file = project_directory.parent / 'output'
        output_file.write_text('not a directory', encoding='utf-8')
        builder = ProjectBuilder(project_directory, runner=quiet_subprocess_runner)

        with self.assertRaises(BuildException):
            builder.build('wheel', output_file)

    def test_backend_invalid_basename_is_rejected(self) -> None:
        temporary_directory = tempfile.TemporaryDirectory(prefix='build-test-')
        self.addCleanup(temporary_directory.cleanup)
        project_directory = Path(temporary_directory.name) / 'project'
        project_directory.mkdir()
        (project_directory / 'pyproject.toml').write_text(
            '[build-system]\nrequires = []\nbuild-backend = "backend"\nbackend-path = ["."]\n',
            encoding='utf-8',
        )
        (project_directory / 'backend.py').write_text(
            'def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):\n'
            '    return "../outside.whl"\n',
            encoding='utf-8',
        )
        builder = ProjectBuilder(project_directory, runner=quiet_subprocess_runner)

        with self.assertRaises(BuildException):
            builder.build('wheel', project_directory.parent / 'dist')

    def test_ex05_composed_summary(self) -> None:
        output = io.StringIO()
        errors = io.StringIO()

        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            ex05_compose.main()

        summary = json.loads(output.getvalue())
        self.assertEqual(summary['artifact'], 'test_no_prepare-1.0.0-py3-none-any.whl')
        self.assertEqual(summary['members'], 1)
        self.assertEqual(summary['metadata'], {'Name': 'test-no-prepare', 'Version': '1.0.0'})
        self.assertRegex(summary['metadata_sha256'], r'^[0-9a-f]{64}$')

    def test_ex06_options_summary(self) -> None:
        output = io.StringIO()

        with contextlib.redirect_stdout(output):
            contextvars.copy_context().run(ex06_options.main)

        self.assertEqual(
            output.getvalue().splitlines(),
            [
                'options: --no-isolation --skip-dependency-check --outdir --report --config-json',
                'report-version: 1.0',
                'artifact: test_setuptools-1.0.0-py3-none-any.whl (wheel)',
            ],
        )

    def test_invalid_build_system_is_rejected(self) -> None:
        temporary_directory = tempfile.TemporaryDirectory(prefix='build-test-')
        self.addCleanup(temporary_directory.cleanup)
        project_directory = Path(temporary_directory.name)
        (project_directory / 'pyproject.toml').write_text(
            '[build-system]\nrequires = "not-an-array"\n',
            encoding='utf-8',
        )

        with self.assertRaises(BuildSystemTableValidationError):
            ProjectBuilder(project_directory)

    def test_non_directory_source_is_rejected(self) -> None:
        temporary_directory = tempfile.TemporaryDirectory(prefix='build-test-')
        self.addCleanup(temporary_directory.cleanup)
        source_file = Path(temporary_directory.name) / 'source.txt'
        source_file.write_text('not a project', encoding='utf-8')

        with self.assertRaises(BuildException):
            ProjectBuilder(source_file)


if __name__ == '__main__':
    unittest.main()
