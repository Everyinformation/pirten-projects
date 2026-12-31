"""预览项目备份清单，展示每个跳过的文件及其对应规则。"""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory

# 直接运行脚本时，优先导入本项目的 pathspec 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pathspec import GitIgnoreSpec


def preview_backup(root: Path) -> None:
    with (root / ".backupignore").open(encoding="utf-8") as rules:
        spec = GitIgnoreSpec.from_lines(rules)

    results = spec.check_tree_files(root, follow_links=False)
    kept = skipped = 0
    for result in sorted(results, key=lambda item: item.file):
        path = Path(result.file).as_posix()
        if result.include:
            rule = str(spec.patterns[result.index]).rstrip("\r\n")
            print(f"跳过  {path}（规则 {rule}）")
            skipped += 1
        else:
            print(f"备份  {path}")
            kept += 1
    print(f"共 {kept + skipped} 个文件，计划备份 {kept} 个，跳过 {skipped} 个。")


def main():
    # 只在临时目录中创建模拟项目，不读取真实项目文件。
    files = {
        ".backupignore": "build/\n__pycache__/\n*.log\n!tests/fixtures/sample.log\n",
        "README.md": "# Demo\n",
        "src/app.py": "print('demo')\n",
        "src/__pycache__/app.pyc": "",
        "build/app.zip": "",
        "logs/debug.log": "debug\n",
        "tests/fixtures/sample.log": "sample\n",
    }
    with TemporaryDirectory() as directory:
        root = Path(directory)
        for name, content in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        preview_backup(root)


if __name__ == "__main__":
    main()
