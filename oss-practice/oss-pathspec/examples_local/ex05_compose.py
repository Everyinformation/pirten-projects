"""用 pathspec 筛选 Markdown 文档，再用标准库在内存中打包成 ZIP。"""

import sys
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

# 直接运行脚本时，优先导入本项目的 pathspec 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pathspec import PathSpec


def build_docs_zip(files: dict[str, str]) -> bytes:
    spec = PathSpec.from_lines("gitignore", ["docs/**/*.md", "!docs/drafts/"])
    buffer = BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
        # 遍历字典时得到路径，选中后再按路径取出正文。
        for name in sorted(spec.match_files(files)):
            archive.writestr(name, files[name])
    return buffer.getvalue()


def main():
    files = {
        "README.md": "# 示例项目\n",
        "docs/index.md": "# 文档首页\n",
        "docs/guide/start.md": "# 快速入门\n",
        "docs/drafts/plan.md": "# 未发布的草稿\n",
        "docs/style.css": "body { margin: 0; }\n",
    }
    data = build_docs_zip(files)
    with ZipFile(BytesIO(data)) as archive:
        names = archive.namelist()
        print(f"{len(files)} 个候选文件，ZIP 中有 {len(names)} 个文件。")
        for name in names:
            title = archive.read(name).decode("utf-8").splitlines()[0]
            print(f"{name}  {title}")


if __name__ == "__main__":
    main()
