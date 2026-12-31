"""Demonstrate less common CLI options through the public CLI API."""

from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT / 'src'))

from build.__main__ import main as build_main  # noqa: E402


def main() -> None:
    fixture = REPOSITORY_ROOT / 'tests' / 'packages' / 'test-setuptools'

    with tempfile.TemporaryDirectory(prefix='build-options-') as temporary_directory:
        project_directory = Path(temporary_directory) / 'project'
        output_directory = Path(temporary_directory) / 'dist'
        report_path = Path(temporary_directory) / 'build-report.json'
        shutil.copytree(fixture, project_directory)

        # Capture the normal CLI progress output so the example can print a stable summary
        # based on the machine-readable report.
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            build_main(
                [
                    '--quiet',
                    '--wheel',
                    '--no-isolation',
                    '--skip-dependency-check',
                    '--outdir',
                    str(output_directory),
                    '--report',
                    str(report_path),
                    '--config-json',
                    '{"demo":{"enabled":true}}',
                    str(project_directory),
                ],
                prog='ex06_options',
            )

        report = json.loads(report_path.read_text(encoding='utf-8'))
        artifact = report['artifacts'][0]
        print('options: --no-isolation --skip-dependency-check --outdir --report --config-json')
        print(f"report-version: {report['version']}")
        print(f"artifact: {artifact['name']} ({artifact['kind']})")


if __name__ == '__main__':
    main()
