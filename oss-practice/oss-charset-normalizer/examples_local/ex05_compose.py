"""组合 pathlib、临时目录和 json 生成多文件编码报告。"""

import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

# 优先使用本项目的源码目录，避免调用环境中已安装的其他版本。
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from charset_normalizer import from_path


with TemporaryDirectory() as temporary_directory:
    workspace = Path(temporary_directory)
    shutil.copyfile(
        PROJECT_ROOT / "data" / "sample-french-1.txt",
        workspace / "legacy_french.txt",
    )
    shutil.copyfile(
        PROJECT_ROOT / "data" / "sample-french.txt",
        workspace / "unicode_french.txt",
    )

    report = []
    for path in sorted(workspace.glob("*.txt")):
        match = from_path(path).best()
        report.append(
            {
                "file": path.name,
                "encoding": match.encoding if match else None,
                "language": match.language if match else "Unknown",
                "chaos": match.percent_chaos if match else None,
            }
        )

    print(json.dumps(report, ensure_ascii=False, indent=2))
