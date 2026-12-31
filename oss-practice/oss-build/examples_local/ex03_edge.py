"""展示 build 对空输入、特殊路径和无效配置的处理。"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT / 'src'))

from build import BuildException, BuildSystemTableValidationError, ProjectBuilder  # noqa: E402
from build.env import DefaultIsolatedEnv  # noqa: E402


def main() -> None:
    environment = DefaultIsolatedEnv()
    environment.install([])
    print('empty requirements: accepted')

    try:
        environment.install(['invalid\nrequirement'])
    except BuildException as exception:
        print(f'invalid requirement: {type(exception).__name__}')

    with tempfile.TemporaryDirectory(prefix='build-edge-') as temporary_directory:
        root = Path(temporary_directory)

        special_project = root / 'project 名 with spaces'
        special_project.mkdir()
        (special_project / 'pyproject.toml').write_text(
            "[build-system]\nrequires = []\nbuild-backend = 'backend'\nbackend-path = ['.']\n",
            encoding='utf-8',
        )
        builder = ProjectBuilder(special_project)
        print(f'special path: {Path(builder.source_dir).name}')

        malformed_project = root / 'malformed'
        malformed_project.mkdir()
        (malformed_project / 'pyproject.toml').write_text(
            '[build-system]\nrequires = "not-an-array"\n',
            encoding='utf-8',
        )
        try:
            ProjectBuilder(malformed_project)
        except BuildSystemTableValidationError as exception:
            print(f'malformed build-system: {type(exception).__name__}: {exception}')

        plain_file = root / 'source.txt'
        plain_file.write_text('not a project', encoding='utf-8')
        try:
            ProjectBuilder(plain_file)
        except BuildException as exception:
            print(f'non-directory source: {type(exception).__name__}')


if __name__ == '__main__':
    main()
