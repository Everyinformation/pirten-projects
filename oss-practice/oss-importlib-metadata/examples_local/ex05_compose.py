"""从仓库中的示例 wheel 读取元数据，将文件清单摘要输出为 CSV。"""

import csv
import sys
from pathlib import Path
from zipfile import ZipFile

if __package__:
    from .ex01_basic import _prepare_local_import
else:
    from ex01_basic import _prepare_local_import


def main():
    _prepare_local_import()
    import importlib_metadata as md

    data = Path(__file__).resolve().parents[1] / 'tests' / 'data'
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['wheel', 'name', 'version', 'files', 'uncompressed_bytes'])
    for wheel in sorted(data.glob('*.whl')):
        # 每个示例 wheel 包含一个发行包，只在该归档内查找元数据。
        (dist,) = md.distributions(path=[str(wheel)])
        with ZipFile(wheel) as archive:
            files = [item for item in archive.infolist() if not item.is_dir()]
        size = sum(item.file_size for item in files)
        writer.writerow([wheel.name, dist.name, dist.version, len(files), size])


if __name__ == '__main__':
    main()
