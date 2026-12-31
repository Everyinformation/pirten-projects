"""读写中文资源路径，比较同一段文字的 NFC 和 NFD 编码结果。"""

import csv
import sys
import unicodedata
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wheel.wheelfile import WheelFile


def main() -> None:
    greeting = "你好，café！🌍"
    # NFC 中的 é 是一个码位，NFD 中则是 e 加组合重音符。
    resources = {
        f"greetings/文案/问候_{form}.txt": unicodedata.normalize(form, greeting)
        for form in ("NFC", "NFD")
    }
    with TemporaryDirectory() as directory:
        path = Path(directory) / "greetings-1.0-py3-none-any.whl"
        with WheelFile(path, "w") as wheel:
            wheel.writestr("greetings/__init__.py", "")
            for name, text in resources.items():
                wheel.writestr(name, text)
            wheel.writestr(
                f"{wheel.dist_info_path}/METADATA",
                "Metadata-Version: 2.1\nName: greetings\nVersion: 1.0\n\n",
            )
            wheel.writestr(
                f"{wheel.dist_info_path}/WHEEL",
                "Wheel-Version: 1.0\nGenerator: ex07_unicode\n"
                "Root-Is-Purelib: true\nTag: py3-none-any\n\n",
            )

        with WheelFile(path) as wheel:
            record = wheel.read(wheel.record_path).decode("utf-8")
            rows = csv.reader(StringIO(record, newline=""))
            entries = {name: (digest, size) for name, digest, size in rows}
            digests = set()
            for name, original in resources.items():
                data = wheel.read(name)
                text = data.decode("utf-8")
                digest, size = entries[name]
                assert text == original
                assert int(size) == len(data)
                assert unicodedata.normalize("NFC", text) == greeting
                digests.add(digest)
                print(f"{name}  {len(text)} 个码位  {size} 个 UTF-8 字节")

            assert len(digests) == 2
            print(f"两份文件的 RECORD 摘要不同，统一为 NFC 后均为「{greeting}」。")


if __name__ == "__main__":
    main()
