"""对比默认格式与零缩进、多行字符串对数组和表的影响。"""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import tomli_w


if __name__ == "__main__":
    config = {
        "formats": ["html", "pdf"],
        "steps": [{"note": "检查配置\r\n生成文档"}],
    }

    print("--- 默认参数 ---")
    print(tomli_w.dumps(config), end="")

    print("\n--- indent=0, multiline_strings=True ---")
    print(tomli_w.dumps(config, indent=0, multiline_strings=True), end="")
