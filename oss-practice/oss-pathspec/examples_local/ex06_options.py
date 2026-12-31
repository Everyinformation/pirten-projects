"""比较路径分隔符和无效规则处理选项对匹配结果的影响。"""

import sys
from functools import partial
from pathlib import Path

# 直接运行脚本时，优先导入本项目的 pathspec 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pathspec import PathSpec
from pathspec.patterns.gitignore import GitIgnorePatternError
from pathspec.patterns.gitignore.basic import GitIgnoreBasicPattern


def main():
    # 同一份清单混用了两种路径分隔符。
    spec = PathSpec.from_lines("gitignore", ["src/**/*.py"], backend="simple")
    paths = ["src/main.py", r"src\pkg\utils.py", "tests/test_main.py"]
    for separators in ((), ("\\",)):
        matches = list(spec.match_files(paths, separators=separators))
        print(f"separators={separators!r} -> {matches}")

    # 把 errors 绑定到规则工厂，逐行编译时使用同一种处理方式。
    rules = ["draft[.txt", "*.md"]
    files = ["draft[.txt", "README.md"]
    for mode in ("legacy", "null", "raise"):
        factory = partial(GitIgnoreBasicPattern, errors=mode)
        try:
            spec = PathSpec.from_lines(factory, rules, backend="simple")
        except GitIgnorePatternError as error:
            print(f"errors={mode!r} -> {type(error).__name__}({error})")
        else:
            print(f"errors={mode!r} -> {list(spec.match_files(files))}")


if __name__ == "__main__":
    main()
