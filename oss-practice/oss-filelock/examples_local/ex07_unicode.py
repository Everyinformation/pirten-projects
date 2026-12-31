"""用 NFC 统一文件名，让不同 Unicode 写法的读写方使用同一把锁。"""

import sys
import unicodedata
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType

# 从本项目加载源码，未构建时仅在内存中补上版本信息。
src = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(src))
if not (src / "filelock" / "version.py").is_file():
    version_module = ModuleType("filelock.version")
    version_module.version = "0+local"
    sys.modules["filelock.version"] = version_module

import filelock

if Path(filelock.__file__).resolve() != src / "filelock" / "__init__.py":
    raise ImportError("请使用本项目的 src/filelock")


def menu_paths(folder: Path, name: str) -> tuple[Path, Path]:
    # 先统一文件名，再从同一个名称派生数据路径和锁路径。
    menu = folder / unicodedata.normalize("NFC", name)
    return menu, menu.with_name(menu.name + ".lock")


def main() -> None:
    with TemporaryDirectory() as directory:
        folder = Path(directory) / "中文菜单"
        folder.mkdir()
        writer_name = "咖啡馆 ☕ Café.txt"  # é 是一个码点
        reader_name = "咖啡馆 ☕ Cafe\u0301.txt"  # e 后接组合重音符
        print("原始文件名相等 =", writer_name == reader_name)

        writer_path, writer_lock = menu_paths(folder, writer_name)
        reader_path, reader_lock = menu_paths(folder, reader_name)
        assert writer_name != reader_name
        assert (writer_path, writer_lock) == (reader_path, reader_lock)
        print("NFC 统一后的锁路径 =", writer_lock.relative_to(directory).as_posix())

        menu = "今日供应拿铁 ☕、抹茶 🍵 和可颂 🥐。"
        reader = filelock.FileLock(reader_lock, blocking=False)
        with filelock.FileLock(writer_lock, timeout=1):
            writer_path.write_text(menu, encoding="utf-8")
            try:
                with reader:
                    raise AssertionError("写入方持锁时，读取方不应取得锁")
            except filelock.Timeout as exc:
                assert Path(exc.lock_file) == writer_lock
                print("写入方持锁时，读取方捕获 Timeout")

        with reader:
            text = reader_path.read_text(encoding="utf-8")
            assert text == menu
            print("释放后读回的内容 =", text)


if __name__ == "__main__":
    main()
