"""把旧编码文本文件转换为 UTF-8 的小应用示例。"""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory

# 优先使用本项目的源码目录，避免调用环境中已安装的其他版本。
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from charset_normalizer import from_path


source_path = PROJECT_ROOT / "data" / "sample-french-1.txt"

with TemporaryDirectory() as temporary_directory:
    normalized_path = Path(temporary_directory) / "sample-french-1.utf8.txt"

    source_match = from_path(source_path).best()
    if source_match is None:
        raise RuntimeError("无法识别旧编码文件")

    normalized_path.write_bytes(source_match.output("utf_8"))
    normalized_match = from_path(normalized_path).best()
    if normalized_match is None:
        raise RuntimeError("无法验证 UTF-8 输出文件")

    print(f"source_file={source_path.name}")
    print(f"source_encoding={source_match.encoding}")
    print(f"source_language={source_match.language}")
    print(f"normalized_encoding={normalized_match.encoding}")
    print(f"normalized_first_line={str(normalized_match).splitlines()[0]!r}")
