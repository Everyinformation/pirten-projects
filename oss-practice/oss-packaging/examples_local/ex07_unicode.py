"""演示中文元数据的 UTF-8 读写和发行包名称校验。"""

import sys
from pathlib import Path


def main() -> None:
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

    from packaging.metadata import Metadata
    from packaging.utils import InvalidName, canonicalize_name

    # 摘要写入 Summary 字段，详细描述写入消息正文。
    metadata = Metadata.from_raw(
        {
            "metadata_version": "2.1",
            "name": "Text_Demo",
            "version": "1.0",
            "summary": "多语言文本示例",
            "description": "你好，世界！Café ☕\n",
        }
    )
    data = metadata.as_rfc822().as_bytes()
    restored = Metadata.from_email(data)
    print("摘要：", restored.summary)
    print("正文：", restored.description, end="")
    unchanged = (
        restored.summary == metadata.summary
        and restored.description == metadata.description
    )
    print("UTF-8 往返后摘要和正文一致：", unchanged)

    # 显式启用名称校验，比较 ASCII 名称与含中文的名称。
    for name in (restored.name, "中文_Demo"):
        try:
            normalized = canonicalize_name(name, validate=True)
        except InvalidName as exc:
            print(f"发行包名 {name!r} -> {type(exc).__name__}")
        else:
            print(f"发行包名 {name!r} -> {normalized}")


if __name__ == "__main__":
    main()
