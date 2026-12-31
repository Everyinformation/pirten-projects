"""命令行单词卡片示例：记住每次复习的数量和下一张卡片的位置。"""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType

CARDS = ("sun 太阳", "moon 月亮", "star 星星", "cloud 云", "rain 雨", "snow 雪")


def review(batch_size: int | None = None) -> tuple[str, ...]:
    from platformdirs import PlatformDirs

    dirs = PlatformDirs("WordCards")

    # 设置由用户指定，下一次启动时沿用。
    if batch_size is not None:
        if batch_size < 1:
            raise ValueError("每次至少复习一张卡片")
        config = dirs.place_config_file("settings.json")
        config.write_text(json.dumps({"batch_size": batch_size}), encoding="utf-8")
    elif (config := dirs.find_config_file("settings.json")) is not None:
        batch_size = json.loads(config.read_text(encoding="utf-8"))["batch_size"]
    else:
        batch_size = 3

    # 进度由程序维护，单独存放在状态目录。
    progress = dirs.place_state_file("next.txt")
    start = int(progress.read_text(encoding="utf-8")) if progress.exists() else 0
    cards = CARDS[start : start + batch_size]
    if not cards:
        print("本轮已复习完毕。")
        return cards

    for number, card in enumerate(cards, start=start + 1):
        print(f"{number}. {card}")
    progress.write_text(str(start + len(cards)), encoding="utf-8")
    return cards


def main() -> None:
    from platformdirs.testing import isolated_dirs

    # 两次模拟启动共用同一个临时目录，退出后自动清理。
    with TemporaryDirectory() as tmp, isolated_dirs(tmp) as root:
        print("第一次启动，设置每次复习 2 张")
        first = review(batch_size=2)
        print("第二次启动，沿用设置并继续复习")
        second = review()
        assert first == CARDS[:2] and second == CARDS[2:4]

        print("临时目录中保存的文件")
        for path in sorted(root.rglob("*")):
            if path.is_file():
                print(path.relative_to(root), "=", path.read_text(encoding="utf-8"))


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
