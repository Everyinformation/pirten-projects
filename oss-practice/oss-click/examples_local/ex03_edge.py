import sys
from pathlib import Path

# 优先从本仓库的 src 目录导入 Click。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import click


@click.command()
@click.argument("text")
@click.option(
    "--count", type=click.IntRange(1, 3), default=1, show_default=True, help="输出次数。"
)
def repeat(text: str, count: int) -> None:
    """重复输出 TEXT，用引号标出空字符串和首尾空格。"""
    for _ in range(count):
        click.echo(repr(text))


if __name__ == "__main__":
    repeat()
