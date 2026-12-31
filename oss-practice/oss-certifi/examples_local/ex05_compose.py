"""在内存中打包本地 CA 证书和 JSON 清单，并读回核对。"""

import json
import ssl
import sys
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import certifi


def bundle_summary():
    bundle = Path(certifi.where())
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_verify_locations(cafile=bundle)
    return {
        "certifi_version": certifi.__version__,
        "bundle": bundle.name,
        "size_bytes": bundle.stat().st_size,
        "pem_blocks": certifi.contents().count("-----BEGIN CERTIFICATE-----"),
        "loaded_ca": context.cert_store_stats()["x509_ca"],
    }


def build_archive(summary):
    buffer = BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
        archive.write(certifi.where(), arcname=summary["bundle"])
        archive.writestr("manifest.json", json.dumps(summary, indent=2))
    buffer.seek(0)
    return buffer


if __name__ == "__main__":
    summary = bundle_summary()
    with ZipFile(build_archive(summary)) as archive:
        manifest = archive.read("manifest.json").decode("utf-8")
        if json.loads(manifest) != summary:
            raise ValueError("归档中的清单与原始摘要不一致")
        if archive.read(summary["bundle"]) != Path(certifi.where()).read_bytes():
            raise ValueError("归档中的证书包与原始文件不一致")
    print(manifest)
