"""用 PathSpec 从一组路径中选出文件名不以 test_ 开头的 Python 文件。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入本项目的 pathspec 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pathspec import PathSpec


def main():
    spec = PathSpec.from_lines("gitignore", ["*.py", "!test_*.py"])
    files = ["main.py", "src/utils.py", "tests/test_utils.py", "README.md"]

    for path in files:
        print(f"match_file({path!r}) = {spec.match_file(path)}")

    print("match_files(files) =", list(spec.match_files(files)))


if __name__ == "__main__":
    main()
