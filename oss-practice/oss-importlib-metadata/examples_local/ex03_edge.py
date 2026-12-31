"""观察 version() 对空名称、未安装的发行包和不同名称写法的处理。"""

if __package__:
    from .ex01_basic import _prepare_local_import
else:
    from ex01_basic import _prepare_local_import


def main():
    _prepare_local_import()
    import importlib_metadata as md

    names = ('', 'ex03-missing-distribution', 'typing-extensions', 'Typing._-Extensions')
    for name in names:
        try:
            version = md.version(name)
        except (ValueError, md.PackageNotFoundError) as exc:
            print(f'{name!r} -> {type(exc).__name__}: {exc}')
        else:
            print(f'{name!r} -> {version}')


if __name__ == '__main__':
    main()
