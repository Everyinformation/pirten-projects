import sys
import unicodedata
from pathlib import Path

# 优先从本仓库的 src 目录导入 Click。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import click


@click.command()
@click.argument("text", metavar="文本")
@click.option(
    "--形式",
    "form",
    type=click.Choice(["原样", "NFC", "NFKC"]),
    default="原样",
    show_default=True,
    help="选择 Unicode 规范化形式。",
)
@click.option("--码点", "show_points", is_flag=True, help="列出每个字符的 Unicode 码点。")
def inspect_text(text: str, form: str, show_points: bool) -> None:
    """显示文本的 Unicode 码点数和 UTF-8 字节数。"""
    if form != "原样":
        text = unicodedata.normalize(form, text)

    click.echo(text)
    click.echo(f"{len(text)} 个码点，UTF-8 编码占 {len(text.encode('utf-8'))} 字节")
    if show_points:
        click.echo(" ".join(f"U+{ord(char):04X}" for char in text))


if __name__ == "__main__":
    inspect_text()
