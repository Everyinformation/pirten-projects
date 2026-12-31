"""用 FileLock 保护一次计数器更新。"""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType

# 优先加载本项目源码。未构建时，仅在内存中补上构建工具生成的版本信息。
src = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(src))
if not (src / "filelock" / "version.py").is_file():
    version_module = ModuleType("filelock.version")
    version_module.version = "0+local"
    sys.modules["filelock.version"] = version_module

from filelock import FileLock


def main() -> None:
    with TemporaryDirectory() as directory:
        counter = Path(directory) / "counter.txt"
        lock = FileLock(Path(directory) / "counter.txt.lock")

        print("进入前持锁:", lock.is_locked)
        with lock:
            print("进入后持锁:", lock.is_locked)
            value = int(counter.read_text(encoding="utf-8")) if counter.exists() else 0
            counter.write_text(str(value + 1), encoding="utf-8")
            print("计数器:", counter.read_text(encoding="utf-8"))
        print("退出后持锁:", lock.is_locked)


if __name__ == "__main__":
    main()
