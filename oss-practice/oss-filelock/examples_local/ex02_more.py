"""比较锁被占用时的非阻塞尝试与限时等待。"""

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

from filelock import FileLock, Timeout


def main() -> None:
    with TemporaryDirectory() as directory:
        path = Path(directory) / "example.lock"
        # 同一线程重复获取同一个实例会重入，用两个实例模拟竞争。
        holder = FileLock(path)
        contender = FileLock(path, timeout=0.1, poll_interval=0.02)

        with holder:
            for blocking in (False, True):
                try:
                    with contender.acquire(blocking=blocking):
                        raise AssertionError("锁被占用时，第二个实例不应成功获取锁")
                except Timeout as exc:
                    assert Path(exc.lock_file) == path
                    print(f"blocking={blocking}，未取得 {path.name}（Timeout）")
                assert holder.is_locked and not contender.is_locked

        # 原持有者已退出，此时只尝试一次也能成功。
        with contender.acquire(blocking=False):
            print("释放后重试成功，当前持锁 =", contender.is_locked)
            assert contender.is_locked
        assert not contender.is_locked
        print("退出后持锁 =", contender.is_locked)


if __name__ == "__main__":
    main()
