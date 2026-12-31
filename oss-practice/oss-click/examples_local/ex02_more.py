import sys
from pathlib import Path

# 优先从本仓库的 src 目录导入 Click。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import click


@click.group()
def cli() -> None:
    """拼接或统计命令行传入的单词。"""


@cli.command()
@click.argument("words", nargs=-1, required=True)
@click.option("-s", "--sep", default=",", show_default=True, help="单词之间的分隔符。")
def join(words: tuple[str, ...], sep: str) -> None:
    """用分隔符拼接单词。"""
    click.echo(sep.join(words))


@cli.command()
@click.argument("words", nargs=-1, required=True)
@click.option("-u", "--unique", is_flag=True, help="重复的单词只计一次。")
def count(words: tuple[str, ...], unique: bool) -> None:
    """统计单词数量。"""
    click.echo(len(set(words)) if unique else len(words))


if __name__ == "__main__":
    cli()
