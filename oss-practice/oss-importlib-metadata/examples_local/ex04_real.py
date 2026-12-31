"""离线检查当前 Python 和已安装的直接依赖是否满足本项目的运行要求。"""

import platform
import tomllib
from pathlib import Path

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet

if __package__:
    from .ex01_basic import _prepare_local_import
else:
    from ex01_basic import _prepare_local_import


def check_project(project):
    _prepare_local_import()
    import importlib_metadata as md

    python = platform.python_version()
    required = SpecifierSet(project['requires-python'])
    status = '满足' if python in required else '不满足'
    print(f'Python {python} {status} {required}')

    for declaration in project['dependencies']:
        req = Requirement(declaration)
        if req.marker and not req.marker.evaluate():
            print(f'[跳过] {req.name}（当前环境不适用）')
            continue

        try:
            installed = md.version(req.name)
        except md.PackageNotFoundError:
            print(f'[缺失] {req.name}{req.specifier}')
        else:
            status = '满足' if installed in req.specifier else '版本不符'
            print(f'[{status}] {req.name}{req.specifier}（已安装 {installed}）')


if __name__ == '__main__':
    path = Path(__file__).resolve().parents[1] / 'pyproject.toml'
    with path.open('rb') as file:
        check_project(tomllib.load(file)['project'])
