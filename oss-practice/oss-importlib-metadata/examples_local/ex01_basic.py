"""在项目根目录运行 python3 -B examples_local/ex01_basic.py。"""

import sys
from pathlib import Path


def main():
    _prepare_local_import()
    import importlib_metadata as md

    name = 'pip'
    print('版本', md.version(name))

    dist = md.distribution(name)
    print('发行包名', dist.name)
    print('简介', dist.metadata['Summary'])


def _prepare_local_import():
    """优先使用仓库源码。离线环境缺少依赖时，仅为本次示例提供兼容处理。"""
    from importlib.util import find_spec
    from types import ModuleType

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    expected = root / 'importlib_metadata' / '__init__.py'
    spec = find_spec('importlib_metadata')
    if not spec or not spec.origin or Path(spec.origin).resolve() != expected:
        raise ImportError('未找到当前仓库的 importlib_metadata 源码')

    if (
        sys.version_info < (3, 15)
        and 'lazy_importer' not in sys.modules
        and find_spec('lazy_importer') is None
    ):
        from contextlib import nullcontext

        # 缺少延迟导入工具时，改为立即导入。
        module = ModuleType('lazy_importer')
        module.lazy_importer = nullcontext
        sys.modules[module.__name__] = module

    if find_spec('zipp') is None:
        import zipfile

        # 本例只查询本地安装的 pip，无需 zipp 对 ZIP 路径的扩展。
        overlay = ModuleType('zipp.compat.overlay')
        overlay.zipfile = zipfile
        sys.modules[overlay.__name__] = overlay


if __name__ == '__main__':
    main()
