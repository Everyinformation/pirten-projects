"""查看本地 certifi 提供的 CA 证书包。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目目录中的 certifi。
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import certifi


if __name__ == "__main__":
    bundle = Path(certifi.where())
    pem = certifi.contents()
    print("证书包相对路径", bundle.relative_to(ROOT))
    print("证书数量", pem.count("-----BEGIN CERTIFICATE-----"))
