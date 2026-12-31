"""限定发行包的搜索范围，再按目标模块和属性筛选入口点。"""

from pathlib import Path

if __package__:
    from .ex01_basic import _prepare_local_import
else:
    from ex01_basic import _prepare_local_import


def main():
    _prepare_local_import()
    import importlib_metadata as md

    data = Path(__file__).resolve().parents[1] / 'tests' / 'data'
    wheels = [str(path) for path in sorted(data.glob('*.whl'))]

    # 先限定搜索路径，再加上发行包名筛选条件。
    scope = md.DistributionFinder.Context(path=wheels)
    names = sorted(dist.name for dist in md.distributions(context=scope))
    print('全部发行包', names)

    query = md.DistributionFinder.Context(path=wheels, name='EXAMPLE')
    (dist,) = md.distributions(context=query)
    print(f'name={query.name!r} -> {dist.name} {dist.version}')

    # 只查看声明，找出指向同一函数的不同命令名。
    commands = dist.entry_points.select(
        group='console_scripts', module='example', attr='main'
    )
    print('example:main ->', sorted(commands.names))


if __name__ == '__main__':
    main()
