"""用 augpath 预览多重扩展名的处理方式，不读写文件。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from boltons.pathutils import augpath


def main():
    source = Path("exports") / "orders.tar.gz"
    print("原路径", source.as_posix())

    # 只改变 multidot，观察插入后缀和替换扩展名的位置。
    for multidot, expected in [
        (False, ("exports/orders.tar_v2.gz", "exports/orders.tar.zip")),
        (True, ("exports/orders_v2.tar.gz", "exports/orders.zip")),
    ]:
        versioned = Path(augpath(source, suffix="_v2", multidot=multidot)).as_posix()
        renamed = Path(augpath(source, ext=".zip", multidot=multidot)).as_posix()
        assert (versioned, renamed) == expected
        print(f"multidot={multidot}  添加后缀 {versioned}  替换扩展名 {renamed}")

    backup = augpath(
        source, dpath="backup", prefix="daily_", suffix="_v2", multidot=True
    )
    assert Path(backup) == Path("backup") / "daily_orders_v2.tar.gz"
    print("组合选项", Path(backup).as_posix())


if __name__ == "__main__":
    main()
