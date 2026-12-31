import sys
from pathlib import Path

# 优先从本仓库的 src 目录导入 Click。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import click


@click.command()
@click.argument("name", default="World")
@click.option("--count", default=1, show_default=True, help="问候次数。")
def hello(name: str, count: int) -> None:
    """向 NAME 问好。"""
    for _ in range(count):
        click.echo(f"Hello, {name}!")


if __name__ == "__main__":
    hello()
