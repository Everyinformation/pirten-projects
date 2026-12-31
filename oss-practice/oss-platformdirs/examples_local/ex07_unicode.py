"""用中文应用名和 Unicode 文件名保存、查找并读回主题配置。"""

import json
import sys
import unicodedata
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType


def main() -> None:
    from platformdirs import PlatformDirs
    from platformdirs.testing import isolated_dirs

    with TemporaryDirectory() as tmp, isolated_dirs(tmp) as root:
        dirs = PlatformDirs("单词卡片 📚", version="β1")

        # 输入中的 e 和重音符是两个码点。应用统一用 NFC 形式保存文件名。
        label = "Cafe\u0301"
        normalized = unicodedata.normalize("NFC", label)
        print(f"NFC 规范化后，{normalized} 的码点数从 {len(label)} 变为 {len(normalized)}")

        relative = Path("主题") / f"{normalized} 配色.json"
        path = dirs.place_config_file(relative)
        settings = {"主题": "咖啡馆 ☕", "语言": "简体中文"}
        path.write_text(json.dumps(settings, ensure_ascii=False), encoding="utf-8")
        print("写入文件", path.relative_to(root))

        # 用预先组合好的 é 查找，验证路径和读回的内容。
        found = dirs.find_config_file("主题/Café 配色.json")
        assert found == path == root / "user_config/单词卡片 📚/β1/主题/Café 配色.json"
        print("找到文件", found.relative_to(root))
        text = found.read_text(encoding="utf-8")
        assert json.loads(text) == settings
        print("读回配置", text)


if __name__ == "__main__":
    # 从本项目的 src 导入。未构建时，仅在内存中补齐构建工具生成的版本信息。
    src = Path(__file__).resolve().parents[1] / "src"
    sys.path.insert(0, str(src))
    if not (src / "platformdirs" / "version.py").is_file():
        version = ModuleType("platformdirs.version")
        version.__version__ = "0+local"
        version.__version_tuple__ = (0, "local")
        sys.modules[version.__name__] = version
    main()
