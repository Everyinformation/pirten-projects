import csv
import sys
from pathlib import Path
from typing import TextIO

# 优先从本仓库的 src 目录导入 Click。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import click


@click.command()
@click.argument("inventory", type=click.File("r", encoding="utf-8-sig"))
@click.option(
    "--min-stock",
    type=click.IntRange(min=0),
    default=5,
    show_default=True,
    help="每种商品要保留的最低库存。",
)
def restock(inventory: TextIO, min_stock: int) -> None:
    """从表头为 name,stock 的 CSV 生成补货清单。用 - 从标准输入读取。"""
    rows = csv.reader(inventory, strict=True)
    shortages = []
    try:
        if next(rows, None) != ["name", "stock"]:
            raise click.ClickException("CSV 表头应为 name,stock。")

        for row in rows:
            if not row:
                continue
            if len(row) != 2 or not row[0].strip():
                raise click.ClickException(f"第 {rows.line_num} 行需要商品名和库存。")
            name, value = row
            try:
                stock = int(value)
                if stock < 0:
                    raise ValueError
            except ValueError:
                raise click.ClickException(
                    f"第 {rows.line_num} 行的库存应为非负整数。"
                ) from None

            if stock < min_stock:
                shortages.append((name.strip(), stock, min_stock - stock))
    except csv.Error as error:
        raise click.ClickException(f"第 {rows.line_num} 行 CSV 格式错误。") from error
    except UnicodeDecodeError as error:
        raise click.ClickException("请使用 UTF-8 编码的 CSV 文件。") from error

    if not shortages:
        click.echo("库存充足，无需补货。")
        return

    total = 0
    for name, stock, needed in shortages:
        click.echo(f"{name}  现有 {stock} 件，需补 {needed} 件")
        total += needed
    click.echo(f"共需补货 {len(shortages)} 种，合计 {total} 件。")


if __name__ == "__main__":
    restock()
