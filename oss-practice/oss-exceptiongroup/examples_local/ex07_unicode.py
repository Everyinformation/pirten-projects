"""按商品编码拆分异常组，匹配全角和半角写法，保留原始文本。"""

import sys
import unicodedata
from pathlib import Path
from types import ModuleType


def matches_a01(error):
    # split() 也会检查组本身，只对校验错误的编码做规范化。
    if not isinstance(error, ValueError):
        return False
    code = str(error).partition("：")[0]
    return unicodedata.normalize("NFKC", code) == "A01"


def main():
    from exceptiongroup import ExceptionGroup, format_exception

    batch = ExceptionGroup(
        "入库校验失败",
        [
            ValueError("Ａ０１：数量必须大于零"),
            ValueError("Ｂ０２：缺少商品名称"),
            ValueError("A01：缺少单位"),
        ],
    )
    batch.add_note("📦 批次：春季入库")

    matched, rest = batch.split(matches_a01)
    if matched is not None:
        matched.add_note("🔎 请核对商品 A01")
    for label, group in [("匹配 A01", matched), ("其他商品", rest)]:
        if group is not None:
            print(label)
            print("".join(format_exception(group)), end="")


if __name__ == "__main__":
    src = Path(__file__).resolve().parents[1] / "src"
    sys.path.insert(0, str(src))

    # 未构建的源码缺少 _version.py，仅在当前进程中补上版本信息。
    if not (src / "exceptiongroup" / "_version.py").is_file():
        version = ModuleType("exceptiongroup._version")
        version.version = "0+local"
        sys.modules[version.__name__] = version

    main()
