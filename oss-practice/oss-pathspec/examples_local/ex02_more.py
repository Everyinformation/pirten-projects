"""用 GitIgnoreSpec 筛选要保留的路径，并查看每条路径的匹配原因。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入本项目的 pathspec 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pathspec import GitIgnoreSpec


def main():
    spec = GitIgnoreSpec.from_lines(["*.zip", "!sample.zip", "dist/"])
    files = ["archive.zip", "fixtures/sample.zip", "dist/sample.zip", "README.md"]

    # 把规则当作忽略清单，取反后得到要保留的路径。
    print("match_files(files) =", list(spec.match_files(files)))
    print("match_files(files, negate=True) =", list(spec.match_files(files, negate=True)))

    for path in files:
        print(spec.check_file(path))


if __name__ == "__main__":
    main()
