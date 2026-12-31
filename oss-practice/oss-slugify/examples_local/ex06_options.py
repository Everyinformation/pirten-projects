"""对比替换阶段、字符引用解码开关和自定义过滤规则。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入本项目的 slugify 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from slugify import slugify


if __name__ == "__main__":
    # 清理前能匹配 &，转小写后能匹配 api。
    rules = [("&", " and "), ("api", "API")]
    for stage in ("pre", "post", "both"):
        result = slugify("R&D API", replacements=rules, replacement_stage=stage)
        print(f"replacement_stage={stage} -> {result}")

    # 每次只关闭一种解码，观察其他引用是否仍能正常解码。
    text = "A &amp; &#66; &#x43;"
    print("默认解码 ->", slugify(text))
    print("entities=False ->", slugify(text, entities=False))
    print("decimal=False ->", slugify(text, decimal=False))
    print("hexadecimal=False ->", slugify(text, hexadecimal=False))

    # 正则匹配要过滤的字符，保留下划线和版本号中的点。
    title = "Release_Notes v2.1!"
    print("默认过滤 ->", slugify(title))
    print("自定义过滤 ->", slugify(title, regex_pattern=r"[^a-z0-9_.-]+"))
