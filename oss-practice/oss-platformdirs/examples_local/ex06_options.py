"""演示 Unix 上日志子目录、按需创建目录和 root 用户的目录选择。"""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType
from unittest.mock import patch


def main() -> None:
    from platformdirs.unix import Unix

    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        # 把用到的用户目录和共享目录都指向临时目录。
        with patch.dict(
            os.environ,
            XDG_STATE_HOME=str(root / "state"),
            XDG_CONFIG_HOME=str(root / "user-config"),
            XDG_CONFIG_DIRS=str(root / "site-config"),
        ):
            default = Unix("WordCards")
            plain = Unix("WordCards", opinion=False)
            log = default.user_log_path
            print("opinion=True  日志目录 =", log.relative_to(root))
            print("opinion=False 日志目录 =", plain.user_log_path.relative_to(root))
            assert log == default.user_state_path / "log"
            assert plain.user_log_path == default.user_state_path

            # 用前面得到的 Path 检查目录，避免提前触发新实例的属性。
            create = Unix("WordCards", ensure_exists=True)
            print("读取属性前，日志目录存在 =", log.exists())
            assert not log.exists()
            created = create.user_log_path
            print("读取属性后，日志目录存在 =", created.is_dir())
            assert created == log and created.is_dir()

            # 仅模拟库对有效用户 ID 的查询，不改变进程权限。
            with patch("platformdirs.unix.geteuid", return_value=0):
                redirected = Unix("WordCards", use_site_for_root=True)
                user = default.user_config_path
                site = redirected.user_config_path
                print("模拟 root，use_site_for_root=False =", user.relative_to(root))
                print("模拟 root，use_site_for_root=True  =", site.relative_to(root))
                assert user == root / "user-config" / "WordCards"
                assert site == default.site_config_path == root / "site-config" / "WordCards"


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
