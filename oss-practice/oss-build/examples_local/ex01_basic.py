"""最基本的 ProjectBuilder 用法示例。

示例使用仓库内的 setuptools 测试项目，并把它复制到临时目录。这样运行示例时
不需要联网，也不会在源码树中留下构建产物。
"""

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

    with tempfile.TemporaryDirectory(prefix='build-example-') as temporary_directory:
        project_directory = Path(temporary_directory) / 'project'
        output_directory = Path(temporary_directory) / 'dist'
        shutil.copytree(fixture, project_directory)

        builder = ProjectBuilder(project_directory, runner=quiet_subprocess_runner)
        artifact = builder.build('wheel', output_directory)

        print(f'source: {fixture.relative_to(REPOSITORY_ROOT)}')
        print(f'build-system.requires: {sorted(builder.build_system_requires)}')
        print(f'built: {Path(artifact).name}')


if __name__ == '__main__':
    main()
