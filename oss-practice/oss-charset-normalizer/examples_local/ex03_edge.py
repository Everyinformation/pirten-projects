"""charset-normalizer 的边界情况示例。"""

from codecs import BOM_UTF8
from pathlib import Path
import sys

# 优先使用本项目的源码目录，避免调用环境中已安装的其他版本。
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from charset_normalizer import from_bytes, is_binary


empty_match = from_bytes(b"").best()
if empty_match is None:
    raise RuntimeError("空输入没有返回结果")
print(f"empty_encoding={empty_match.encoding}")
print(f"empty_text={str(empty_match)!r}")

bom_match = from_bytes(BOM_UTF8 + "café".encode("utf-8")).best()
if bom_match is None:
    raise RuntimeError("带 BOM 的输入没有返回结果")
print(f"bom_encoding={bom_match.encoding}")
print(f"bom_detected={bom_match.bom}")
print(f"bom_text={str(bom_match)!r}")

binary_payload = b"\x00\x01\x02\x03\xff\xfe" * 100
print(f"binary_is_binary={is_binary(binary_payload)}")

try:
    from_bytes("this is text, not bytes")
except TypeError as error:
    print(f"invalid_type_error={type(error).__name__}")
