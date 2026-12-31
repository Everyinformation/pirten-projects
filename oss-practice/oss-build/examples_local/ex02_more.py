"""在隔离环境中使用 ProjectBuilder。"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT / 'src'))

from build import ProjectBuilder  # noqa: E402
from build.env import DefaultIsolatedEnv  # noqa: E402
from pyproject_hooks import quiet_subprocess_runner  # noqa: E402


def main() -> None:
    fixture = REPOSITORY_ROOT / 'tests' / 'packages' / 'test-no-prepare'

    with tempfile.TemporaryDirectory(prefix='build-example-') as temporary_directory:
        project_directory = Path(temporary_directory) / 'project'
        output_directory = Path(temporary_directory) / 'dist'
        shutil.copytree(fixture, project_directory)

        with DefaultIsolatedEnv() as environment:
            builder = ProjectBuilder.from_isolated_env(
                environment,
                project_directory,
                runner=quiet_subprocess_runner,
            )
            environment.install(builder.build_system_requires)
            artifact = builder.build('wheel', output_directory)

            print(f'source: {fixture.relative_to(REPOSITORY_ROOT)}')
            print(f'isolated: {environment.python_executable != sys.executable}')
            print(f'built: {Path(artifact).name}')


if __name__ == '__main__':
    main()
