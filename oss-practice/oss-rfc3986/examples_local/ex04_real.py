"""离线整理文档页中的链接，生成待检查的站内页面清单。"""

import sys
from pathlib import Path

# 优先导入本项目 src 目录下的 rfc3986。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rfc3986 import uri_reference


def collect_pages(page_url, hrefs):
    """按链接首次出现的顺序收集页面，跳过当前页和重复页。"""
    base = uri_reference(page_url).normalize().copy_with(fragment=None)
    seen = {base.unsplit()}
    pages = []

    for href in hrefs:
        target = uri_reference(href).resolve_with(base, strict=True).normalize()
        if target.scheme != base.scheme or target.authority != base.authority:
            continue

        # 同一页的不同锚点只检查一次，查询参数可能改变页面内容。
        url = target.copy_with(fragment=None).unsplit()
        if url not in seen:
            seen.add(url)
            pages.append(url)

    return pages


def main():
    page_url = "https://docs.example.org/guide/start.html"
    # 模拟从文档页提取的 href，无需下载网页。
    hrefs = [
        "../install.html#linux",
        "https://DOCS.EXAMPLE.ORG/install.html#windows",
        "./next.html",
        "?lang=zh",
        "/search?q=quick start",
        "#contents",
        "//example.org/news",
        "http://docs.example.org/archive.html",
    ]

    pages = collect_pages(page_url, hrefs)
    print(f"当前页 {page_url}")
    print(f"从 {len(hrefs)} 个链接中整理出 {len(pages)} 个待检查页面")
    for index, url in enumerate(pages, start=1):
        print(f"{index}. {url}")


if __name__ == "__main__":
    main()
