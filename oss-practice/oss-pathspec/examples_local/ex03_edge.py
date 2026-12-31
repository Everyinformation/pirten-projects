"""检查空输入、文件名中的特殊字符和未闭合的方括号。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入本项目的 pathspec 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pathspec import GitIgnoreSpec
from pathspec.patterns.gitignore import GitIgnorePatternError
from pathspec.patterns.gitignore.spec import GitIgnoreSpecPattern


def main():
    # 空规则集和空路径列表是两种不同的输入。
    empty = GitIgnoreSpec.from_lines([])
    print("empty rules =", empty.check_file("notes.txt"))
    spec = GitIgnoreSpec.from_lines(["*.txt"])
    print("empty files =", list(spec.match_files([])))

    # 行首的 # 会开始一行注释，转义后才能按字面匹配整个文件名。
    name = "#draft[1].txt"
    print("unescaped =", GitIgnoreSpec.from_lines([name]).match_file(name))
    escaped = GitIgnoreSpecPattern.escape(name)
    print("escaped pattern =", escaped)
    literal = GitIgnoreSpec.from_lines([escaped])
    print("escaped matches =", list(literal.match_files([name, "#draft1.txt"])))

    # 对同一条无效规则，比较默认处理和严格模式。
    invalid = "report[.txt"
    print("default =", GitIgnoreSpec.from_lines([invalid]).check_file(invalid))
    try:
        GitIgnoreSpecPattern(invalid, errors="raise")
    except GitIgnorePatternError as error:
        print(f"strict = {type(error).__name__}({error})")


if __name__ == "__main__":
    main()
