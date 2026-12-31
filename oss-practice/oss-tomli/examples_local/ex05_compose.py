"""用 TOML 配置列顺序和分隔符，在内存中生成库存 CSV。"""

import csv
from io import StringIO
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import tomli


def main():
    config = tomli.loads("""
        [export]
        columns = ["name", "stock"]
        delimiter = ","

        [[products]]
        name = "笔记本, A5"
        stock = 12

        [[products]]
        name = "铅笔"
        stock = 30
    """)

    export = config["export"]
    with StringIO(newline="") as output:
        writer = csv.DictWriter(
            output,
            fieldnames=export["columns"],
            delimiter=export["delimiter"],
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(config["products"])
        print(output.getvalue(), end="")


if __name__ == "__main__":
    main()
