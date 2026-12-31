"""核对证书包内容，并用 PEM 文本离线加载受信任的 CA。"""

import ssl
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import certifi


if __name__ == "__main__":
    pem = certifi.contents()
    bundle = Path(certifi.where())
    if pem != bundle.read_text(encoding="ascii"):
        raise ValueError("contents() 返回的文本与证书包文件不一致")
    print("证书包文本一致")

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_verify_locations(cadata=pem)
    print("已加载的 CA 证书数量", context.cert_store_stats()["x509_ca"])
