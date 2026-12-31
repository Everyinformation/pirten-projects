"""将含中文域名、路径、查询参数和片段的 IRI 转成 ASCII URI。"""

import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote

# 优先导入本项目 src 目录下的 rfc3986。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rfc3986 import iri_reference


def main():
    text = "https://例子.测试/搜索?q=雪#结果"
    iri = iri_reference(text)
    print("原始 IRI", text)
    print("解析后的域名", iri.host)
    print("解析后的路径", iri.path)

    # 逐个域名标签使用 Python 内置的 IDNA 编码器。
    uri = iri.encode(idna_encoder=lambda label: label.encode("idna"))
    print("ASCII 域名", uri.host)
    print("完整 URI", uri.unsplit())

    # 分别解码各组件，保留 URI 的结构。
    print("解码后的路径", unquote(uri.path))
    print("解码后的搜索词", parse_qs(uri.query)["q"][0])
    print("解码后的片段", unquote(uri.fragment))


if __name__ == "__main__":
    main()
