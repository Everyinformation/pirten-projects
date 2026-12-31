"""一个适合在 CI 中运行的本地发布构建检查。"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT / 'src'))

from build import ProjectBuilder  # noqa: E402
from pyproject_hooks import quiet_subprocess_runner  # noqa: E402


def main() -> None:
    fixture = REPOSITORY_ROOT / 'tests' / 'packages' / 'test-setuptools'

    with tempfile.TemporaryDirectory(prefix='build-release-') as temporary_directory:
        project_directory = Path(temporary_directory) / 'project'
        output_directory = Path(temporary_directory) / 'dist'
        shutil.copytree(fixture, project_directory)

        builder = ProjectBuilder(project_directory, runner=quiet_subprocess_runner)
        missing = builder.check_dependencies('wheel')
        if missing:
            details = ', '.join(' -> '.join(chain) for chain in sorted(missing))
            raise RuntimeError(f'unmet build dependencies: {details}')

        artifacts = [
            builder.build('sdist', output_directory),
            builder.build('wheel', output_directory),
        ]

        print(f'project: {fixture.relative_to(REPOSITORY_ROOT)}')
        print(f'build-system.requires: {sorted(builder.build_system_requires)}')
        print('dependency check: passed')
        print('artifacts:')
        for artifact in artifacts:
            print(f'- {Path(artifact).name}')


if __name__ == '__main__':
    main()
