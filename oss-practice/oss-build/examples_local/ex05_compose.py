"""Combine ProjectBuilder with standard-library artifact inspection tools."""

from __future__ import annotations

import hashlib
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

    with tempfile.TemporaryDirectory(prefix='build-compose-') as temporary_directory:
        project_directory = Path(temporary_directory) / 'project'
        output_directory = Path(temporary_directory) / 'dist'
        shutil.copytree(fixture, project_directory)

        builder = ProjectBuilder(project_directory, runner=quiet_subprocess_runner)
        artifact = Path(builder.build('wheel', output_directory))

        with zipfile.ZipFile(artifact) as wheel:
            member_count = len(wheel.namelist())
            metadata_name = next(name for name in wheel.namelist() if name.endswith('.dist-info/METADATA'))
            metadata_bytes = wheel.read(metadata_name)
            metadata = Parser().parsestr(metadata_bytes.decode('utf-8'))

        summary = {
            'artifact': artifact.name,
            'members': member_count,
            'metadata': {
                'Name': metadata['Name'],
                'Version': metadata['Version'],
            },
            'metadata_sha256': hashlib.sha256(metadata_bytes).hexdigest(),
        }
        print(json.dumps(summary, ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
