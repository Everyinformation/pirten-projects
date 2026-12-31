"""用同一个 Validator 检查多个 URI 的必填组件、格式和允许值。"""

import sys
from pathlib import Path

# 优先导入本项目 src 目录下的 rfc3986。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rfc3986 import uri_reference
from rfc3986.exceptions import ValidationError
from rfc3986.validators import Validator


def main():
    # 端口可以省略。显式指定时，只允许 443 和 8443。
    rules = (
        Validator()
        .require_presence_of("scheme", "host")
        .check_validity_of("host", "port")
        .allow_schemes("https")
        .allow_ports("443", "8443")
    )

    for uri in (
        "https://example.org/docs",
        "https://example.org:8443/docs",
        "//example.org/docs",
        "http://example.org/docs",
        "https://example.org:8080/docs",
        "https://example.org:70000/docs",
    ):
        ref = uri_reference(uri)
        try:
            rules.validate(ref)
        except ValidationError as error:
            print(uri, "->", type(error).__name__)
        else:
            print(uri, "-> 通过")


if __name__ == "__main__":
    main()
