"""验证特殊字符锁路径和 poll_interval 的取值边界。"""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType

# 加载本项目源码。未构建时，仅在内存中补上版本信息。
src = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(src))
if not (src / "filelock" / "version.py").is_file():
    version_module = ModuleType("filelock.version")
    version_module.version = "0+local"
    sys.modules["filelock.version"] = version_module

from filelock import FileLock


def main() -> None:
    with TemporaryDirectory() as directory:
        path = Path(directory) / "任务 记录 #1.lock"
        lock = FileLock(path, timeout=0)

        # 负数轮询间隔会在尝试加锁前被拒绝。
        try:
            with lock.acquire(poll_interval=-0.01):
                raise AssertionError("负数轮询间隔应触发 ValueError")
        except ValueError as exc:
            print(f"ValueError: {exc}")
        assert not lock.is_locked and lock.lock_counter == 0
        print("参数错误后持锁 =", lock.is_locked)

        # 零是合法的轮询间隔。复用同一实例，验证特殊字符路径。
        with lock.acquire(poll_interval=0):
            assert lock.is_locked and path.is_file()
            print(f"poll_interval=0，成功获取 {path.name}")
        assert not lock.is_locked and lock.lock_counter == 0
        print("退出后持锁 =", lock.is_locked)


if __name__ == "__main__":
    main()
