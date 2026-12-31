"""比较 parameterize 在不同 separator 设置下生成的 URL 短串。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入本地包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import inflection


if __name__ == "__main__":
    title = "Café & Tea Menu!"
    print("title =", repr(title))
    print("parameterize(title) ->", inflection.parameterize(title))
    print('parameterize(title, separator="_") ->',
          inflection.parameterize(title, separator="_"))
    print('parameterize(title, separator="") ->',
          inflection.parameterize(title, separator=""))
