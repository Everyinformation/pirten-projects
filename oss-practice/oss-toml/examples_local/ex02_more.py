"""用 load 和 dump 读写内存中的文本文件，自定义字典类型和数组格式。"""

import sys
from collections import OrderedDict
from io import StringIO
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 toml 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import toml


def main():
    source = StringIO('name = "demo"\nports = [8000, 8001]\n')
    config = toml.load(source, _dict=OrderedDict)
    assert isinstance(config, OrderedDict)
    print("读取结果：", config)

    output = StringIO()
    encoder = toml.TomlArraySeparatorEncoder(separator=",\n")
    text = toml.dump(config, output, encoder=encoder)
    assert text == output.getvalue()
    print("写出的 TOML：")
    print(text, end="")

    # 写入后游标在末尾，回到开头再读。
    output.seek(0)
    assert toml.load(output, _dict=OrderedDict) == config


if __name__ == "__main__":
    main()
