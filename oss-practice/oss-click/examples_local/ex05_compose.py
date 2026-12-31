import json
import sys
from collections import Counter
from pathlib import Path
from typing import TextIO

# 优先从本仓库的 src 目录导入 Click。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import click


def count_levels(source: TextIO) -> Counter[str]:
    counts: Counter[str] = Counter()
    for number, line in enumerate(source, start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as error:
            raise click.ClickException(f"第 {number} 行不是有效的 JSON。") from error

        level = record.get("level") if isinstance(record, dict) else None
        if not isinstance(level, str) or not level.strip():
            raise click.ClickException(f"第 {number} 行的 level 必须是非空字符串。")
        counts[level.strip().upper()] += 1
    return counts


@click.command()
@click.argument("source", type=click.File("r", encoding="utf-8"))
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["text", "json"]),
    default="text",
    show_default=True,
    help="汇总结果的输出格式。",
)
def summarize(source: TextIO, output_format: str) -> None:
    """统计每行一个 JSON 对象的日志级别。用 - 从标准输入读取。"""
    counts = count_levels(source)
    if output_format == "json":
        click.echo(json.dumps(counts, ensure_ascii=False, sort_keys=True))
    elif not counts:
        click.echo("没有日志记录。")
    else:
        for level, count in counts.most_common():
            click.echo(f"{level}  {count}")


if __name__ == "__main__":
    summarize()
