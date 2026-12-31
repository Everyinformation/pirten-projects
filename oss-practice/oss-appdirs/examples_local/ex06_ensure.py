"""在临时目录中创建应用数据目录，写入并读回一个小文件。"""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import appdirs


def main():
    with TemporaryDirectory(prefix="appdirs-demo-") as tmp:
        root = Path(tmp).resolve()
        with patch.dict(os.environ, HOME=str(root), XDG_DATA_HOME=str(root / "data")):
            data_dir = Path(appdirs.user_data_dir("MyApp")).resolve()

        # 写入前检查目录归属。路径超出临时目录时，relative_to 会抛出异常。
        relative_dir = data_dir.relative_to(root)
        os.makedirs(data_dir, exist_ok=True)
        os.makedirs(data_dir, exist_ok=True)  # 目录已存在时也可以再次调用
        print(f"目录 {relative_dir} 创建成功，重复调用也成功")

        file_path = data_dir / "hello.txt"
        message = "Hello, MyApp!"
        with file_path.open("x", encoding="utf-8") as stream:
            stream.write(message)
        if file_path.read_text(encoding="utf-8") != message:
            raise ValueError("读回的内容与写入的内容不一致")
        print(f"文件 {file_path.relative_to(root)} 写入成功，读回内容一致")

    if root.exists():
        raise RuntimeError("临时目录未清理")
    print("临时目录及其中的文件已清理")


if __name__ == "__main__":
    main()
