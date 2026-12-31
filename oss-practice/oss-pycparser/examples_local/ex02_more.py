"""用 parse_file 和 C23 解析器读取文件，查看布尔变量的声明。"""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory

# 直接运行脚本时，优先导入本仓库的 pycparser。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pycparser import CParser, parse_file


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        path = Path(directory) / "flags.c"
        path.write_text("bool enabled = true;\n", encoding="utf-8")
        tree = parse_file(
            str(path),
            use_cpp=False,
            parser=CParser(dialect="c23"),
            encoding="utf-8",
        )

    declaration = tree.ext[0]
    declaration.show(attrnames=True, showemptyattrs=False)
