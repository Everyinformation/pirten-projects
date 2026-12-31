"""演示 IniConfig.parse 的 encoding 参数何时生效。"""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from iniconfig import IniConfig


def main() -> None:
    with TemporaryDirectory() as directory:
        path = Path(directory) / "display.ini"
        path.write_text("[显示]\n主题 = 深色\n", encoding="utf-16")

        try:
            IniConfig.parse(path)
        except UnicodeDecodeError:
            print("默认 UTF-8 读取文件失败，捕获到 UnicodeDecodeError")
        else:
            raise AssertionError("带 UTF-16 字节顺序标记的文件不应被当作 UTF-8 读取")

        config = IniConfig.parse(path, encoding="utf-16")
        assert config["显示"]["主题"] == "深色"
        print(f"指定 UTF-16 读取文件，主题为「{config['显示']['主题']}」")

        # data 已经是字符串，解析时无需打开文件或按 encoding 解码。
        override = IniConfig.parse(path, data="[显示]\n主题 = 浅色", encoding="ascii")
        assert override["显示"]["主题"] == "浅色"
        print(f"直接传入 data，主题为「{override['显示']['主题']}」")


if __name__ == "__main__":
    main()
