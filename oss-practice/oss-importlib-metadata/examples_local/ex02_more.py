"""按分组和名称查找 pip 的命令行入口点。"""

if __package__:
    from .ex01_basic import _prepare_local_import
else:
    from ex01_basic import _prepare_local_import


def main():
    _prepare_local_import()
    import importlib_metadata as md

    matches = md.entry_points(group='console_scripts', name='pip')
    print('匹配数量', len(matches))
    for entry in matches:
        # 只查看入口点声明，不调用 load() 加载目标模块。
        print(f'[{entry.group}] {entry.name} -> {entry.value}')


if __name__ == '__main__':
    main()
