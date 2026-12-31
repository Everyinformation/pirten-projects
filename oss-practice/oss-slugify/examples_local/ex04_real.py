"""为新发布的博客文章生成带独立编号的 URL 路径。"""

import sys
from pathlib import Path
from urllib.parse import quote

# 直接运行脚本时，优先导入本项目的 slugify 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from slugify import slugify


def build_post_path(post_id: int, title: str) -> str:
    slug = slugify(title, allow_unicode=True) or "post"
    return f"/posts/{post_id}/{quote(slug, safe='')}/"


if __name__ == "__main__":
    posts = [
        (101, "Python Tips!"),
        (102, "Python: Tips"),
        (103, "Python 入门"),
        (104, "???"),
    ]
    for post_id, title in posts:
        print(f"{title!r} -> {build_post_path(post_id, title)}")
