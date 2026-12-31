"""为 mdBook 生成本地预览或发布用的 book.toml（Python 3.11+）。"""

import argparse
import sys
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import tomli_w


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", action="store_true", help="生成发布配置")
    args = parser.parse_args()

    config = {
        "book": {"title": "项目手册", "language": "zh-CN", "src": "docs"},
        "build": {
            "build-dir": "public" if args.release else "preview",
            "create-missing": not args.release,
        },
    }

    # 用临时目录演示文件写入，避免覆盖项目已有的配置。
    with TemporaryDirectory() as directory:
        path = Path(directory) / "book.toml"
        with path.open("wb") as fp:
            tomli_w.dump(config, fp)
        with path.open("rb") as fp:
            if tomllib.load(fp) != config:
                raise ValueError("读回的配置与原配置不一致")
        print(path.read_text(encoding="utf-8"), end="")


if __name__ == "__main__":
    main()
