import sys
from pathlib import Path

# 优先从本仓库的 src 目录导入 Click。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import click


@click.command()
@click.option(
    "--task",
    "tasks",
    type=(str, click.IntRange(min=1)),
    multiple=True,
    default=(("阅读", 15), ("练习", 30)),
    metavar="NAME MINUTES",
    help="指定任务名和分钟数，可重复使用。省略时安排阅读 15 分钟和练习 30 分钟。",
)
@click.option(
    "--sort/--no-sort",
    default=True,
    show_default=True,
    help="按耗时从长到短排列，关闭后保留输入顺序。",
)
@click.option("-v", "--verbose", count=True, help="-v 显示明细，-vv 额外显示累计时间。")
def plan(tasks: tuple[tuple[str, int], ...], sort: bool, verbose: int) -> None:
    """汇总学习计划的任务数和总时长。"""
    ordered = sorted(tasks, key=lambda task: task[1], reverse=True) if sort else tasks
    total = 0
    for name, minutes in ordered:
        total += minutes
        if verbose:
            line = f"{name}  {minutes} 分钟"
            if verbose >= 2:
                line += f"（累计 {total} 分钟）"
            click.echo(line)
    click.echo(f"共 {len(tasks)} 项，合计 {total} 分钟。")


if __name__ == "__main__":
    plan()
