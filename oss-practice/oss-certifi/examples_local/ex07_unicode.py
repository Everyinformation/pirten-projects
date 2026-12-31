"""离线验证带中文目录和文件名的 CA 证书包路径。"""

import os
import shutil
import ssl
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import certifi


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        bundle = Path(tmp) / "证书目录" / "受信任的根证书.pem"
        bundle.parent.mkdir()
        shutil.copyfile(certifi.where(), bundle)

        # 与接收字节路径的接口交互时，使用系统的文件系统编码。
        path_bytes = os.fsencode(bundle)
        restored = Path(os.fsdecode(path_bytes))
        if restored != bundle:
            raise ValueError("中文路径编解码后发生变化")

        # 文件名含中文，PEM 文本仍按 ASCII 读取。
        if restored.read_text(encoding="ascii") != certifi.contents():
            raise ValueError("副本与原始证书包的文本不一致")

        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.load_verify_locations(cafile=restored)
        count = context.cert_store_stats()["x509_ca"]
        if not count:
            raise RuntimeError("未加载任何 CA 证书")

        print("临时目录内的路径", restored.relative_to(tmp))
        print("中文路径编解码前后一致")
        print("副本与 certifi.contents() 的文本一致")
        print("从中文路径加载的 CA 证书数量", count)
