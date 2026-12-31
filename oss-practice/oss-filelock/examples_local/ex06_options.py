"""演示用 is_singleton 复用锁实例，用 cancel_check 提前结束等待。"""

import sys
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


def main() -> None:
    with TemporaryDirectory() as directory:
        path = Path(directory) / "report.lock"
        first = filelock.FileLock(path, is_singleton=True)
        second = filelock.FileLock(str(path), is_singleton=True)
        assert first is second
        print("两次构造复用同一实例 =", first is second)

        # 单独创建一个竞争者，避免它也重入同一个锁。
        waiter = filelock.FileLock(path, timeout=5, poll_interval=0.01)
        checks = 0

        def cancel_after_three_checks() -> bool:
            nonlocal checks
            checks += 1
            return checks >= 3

        with first:
            with second:
                assert first.lock_counter == 2
                print("嵌套持锁层数 =", first.lock_counter)
            assert first.lock_counter == 1

            try:
                with waiter.acquire(cancel_check=cancel_after_three_checks):
                    raise AssertionError("外层锁仍被持有，竞争者不应取得锁")
            except filelock.Timeout as exc:
                assert checks == 3 and not waiter.is_locked
                print(f"第 {checks} 次检查时取消等待，捕获 {type(exc).__name__}")
            assert first.is_locked
            print("取消后外层仍持锁 =", first.is_locked)

        with waiter.acquire(blocking=False):
            assert waiter.is_locked
            print("外层释放后，竞争者取得锁 =", waiter.is_locked)


if __name__ == "__main__":
    main()
