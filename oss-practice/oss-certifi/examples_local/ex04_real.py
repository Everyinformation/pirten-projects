"""HTTPS 客户端启动自检，离线检查本地 CA 证书包和验证设置。"""

import ssl
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import certifi


def build_tls_context() -> ssl.SSLContext:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_verify_locations(cafile=certifi.where())
    if not context.cert_store_stats()["x509_ca"]:
        raise RuntimeError("未加载任何 CA 证书")
    if context.verify_mode != ssl.CERT_REQUIRED or not context.check_hostname:
        raise RuntimeError("客户端必须验证服务器证书并检查主机名")
    return context


if __name__ == "__main__":
    try:
        context = build_tls_context()
    except (OSError, RuntimeError) as error:
        raise SystemExit(f"HTTPS 客户端启动自检失败：{error}")

    print("已加载的 CA 证书数量", context.cert_store_stats()["x509_ca"])
    print("服务器证书验证和主机名检查均已启用")
    print("HTTPS 客户端启动自检通过")
