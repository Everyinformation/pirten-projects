"""Build a project whose path and metadata contain Unicode text."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import zipfile
from email.parser import Parser
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT / 'src'))

from build import ProjectBuilder  # noqa: E402
from pyproject_hooks import quiet_subprocess_runner  # noqa: E402


def main() -> None:
    fixture = REPOSITORY_ROOT / 'tests' / 'packages' / 'test-no-prepare'

    with tempfile.TemporaryDirectory(prefix='build-unicode-') as temporary_directory:
        project_directory = Path(temporary_directory) / '项目 中文 with spaces'
        output_directory = Path(temporary_directory) / 'dist'
        shutil.copytree(fixture, project_directory)

        pyproject = (project_directory / 'pyproject.toml').read_text(encoding='utf-8')
        pyproject = pyproject.replace('name = "test-no-prepare"', 'name = "示例包"')
        pyproject = pyproject.replace(
            'description = "Test extracting metadata from a backend w/out `prepare_metadata_for_build_wheel` hook"',
            'description = "用于演示中文元数据"',
        )
        (project_directory / 'pyproject.toml').write_text(pyproject, encoding='utf-8')

        builder = ProjectBuilder(project_directory, runner=quiet_subprocess_runner)
        artifact = Path(builder.build('wheel', output_directory))

        with zipfile.ZipFile(artifact) as wheel:
            metadata_name = next(name for name in wheel.namelist() if name.endswith('.dist-info/METADATA'))
            metadata = Parser().parsestr(wheel.read(metadata_name).decode('utf-8'))

        print(f'source-directory: {project_directory.name}')
        print(f'artifact: {artifact.name}')
        print(
            json.dumps(
                {'Description': metadata['Summary'], 'Name': metadata['Name']},
                ensure_ascii=False,
                sort_keys=True,
            )
        )


if __name__ == '__main__':
    main()
