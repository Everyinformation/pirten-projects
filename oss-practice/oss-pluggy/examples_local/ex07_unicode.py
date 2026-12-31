"""用中文钩子比较原始文本和 NFC 规范化后的 Unicode 码位。"""

from pathlib import Path
import sys
import unicodedata

# 优先使用本仓库 src/ 下的 pluggy。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pluggy


PROJECT = "文本预览"
hookspec = pluggy.HookspecMarker(PROJECT)
hookimpl = pluggy.HookimplMarker(PROJECT)


class TextSpec:
    @hookspec
    def 预览(self, 文本):
        """返回版本名称和对应的文本。"""


class OriginalText:
    @hookimpl(tryfirst=True)
    def 预览(self, 文本):
        return "原文", 文本


class NormalizedText:
    @hookimpl
    def 预览(self, 文本):
        return "NFC", unicodedata.normalize("NFC", 文本)


def main():
    pm = pluggy.PluginManager(PROJECT)
    pm.add_hookspecs(TextSpec)
    pm.register(OriginalText())
    pm.register(NormalizedText())

    # 末尾的 e 和组合重音符是两个码位，显示时看起来像一个 é。
    sample = "你好，𠮷🌏 Cafe\u0301"
    for label, text in pm.hook.预览(文本=sample):
        print(f"{label}（{len(text)} 个码位）{text}")
        print(" ".join(f"U+{ord(char):04X}" for char in text))


if __name__ == "__main__":
    main()
