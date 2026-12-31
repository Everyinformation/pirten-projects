"""用中文路径和 emoji 演示单字符匹配及 Unicode 规范化。"""

import sys
from pathlib import Path
from unicodedata import normalize

# 直接运行脚本时，优先导入本项目的 pathspec 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pathspec import PathSpec


def main():
    # ? 匹配一个非斜杠码点。看起来像一个符号的 emoji 也可能含多个码点。
    spec = PathSpec.from_lines("gitignore", ["笔记/?.md"], backend="simple")
    for stem in ("春", "春天", "🌸", "👍🏽"):
        path = f"笔记/{stem}.md"
        print(f"{path}（{stem} 占 {len(stem)} 个码点） -> {spec.match_file(path)}")

    # 同一个 é 可以写成单个码点，也可以写成 e 加组合重音符。
    rule = normalize("NFC", "资料/café.txt")
    literal = PathSpec.from_lines("gitignore", [rule], backend="simple")
    decomposed = normalize("NFD", rule)
    print("NFC 路径直接匹配 ->", literal.match_file(rule))
    print("NFD 路径直接匹配 ->", literal.match_file(decomposed))
    restored = normalize("NFC", decomposed)
    print("NFD 路径转回 NFC 后匹配 ->", literal.match_file(restored))


if __name__ == "__main__":
    main()
