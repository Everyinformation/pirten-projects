"""用 platformdirs 定位配置和日志，用 configparser 合并设置，再用 logging 记录复习情况。"""

import logging
import sys
from configparser import ConfigParser
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType


def main() -> None:
    from platformdirs import PlatformDirs
    from platformdirs.testing import isolated_dirs

    with TemporaryDirectory() as tmp, isolated_dirs(tmp) as root:
        dirs = PlatformDirs("WordCards")

        # 在临时目录模拟共享默认配置和用户自定义配置。
        shared = dirs.site_config_path / "settings.ini"
        shared.parent.mkdir(parents=True)
        shared.write_text("[review]\nbatch_size = 2\nlog_level = WARNING\n", encoding="utf-8")
        user = dirs.place_config_file("settings.ini")
        user.write_text("[review]\nlog_level = INFO\n", encoding="utf-8")

        # 查找时用户优先。ConfigParser 后读的值优先，因此要反过来加载。
        config = ConfigParser()
        files = dirs.find_config_files("settings.ini")
        loaded = config.read(reversed(files), encoding="utf-8")
        for file in loaded:
            print("加载配置", Path(file).relative_to(root))
        batch_size = config.getint("review", "batch_size")
        level = config["review"]["log_level"]
        print("batch_size =", batch_size)
        print("log_level =", level)

        # 将日志写到应用的日志目录。INFO 级别会过滤 DEBUG 消息。
        log_path = dirs.place_log_file("review.log")
        logger = logging.getLogger("WordCards")
        logger.setLevel(level)
        handler = logging.FileHandler(log_path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
        logger.addHandler(handler)
        try:
            logger.debug("已加载配置")
            logger.info("本次复习 %d 张卡片", batch_size)
        finally:
            logger.removeHandler(handler)
            handler.close()

        print("日志文件", log_path.relative_to(root))
        content = log_path.read_text(encoding="utf-8")
        print(content, end="")
        assert content.splitlines() == ["INFO 本次复习 2 张卡片"]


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
