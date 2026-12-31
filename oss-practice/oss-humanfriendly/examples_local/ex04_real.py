"""用模拟数据检查备份盘能否容纳全部归档并保留指定的空闲空间。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先从本项目根目录导入 humanfriendly。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from humanfriendly import format_size, parse_size


def check_space(available, backup_bytes, reserve_bytes):
    """按字节判断空间是否足够，输出时再换算单位。"""
    remaining = parse_size(available) - backup_bytes
    if remaining < reserve_bytes:
        shortfall = reserve_bytes - remaining
        return f"空间不足，还需释放约 {format_size(shortfall, binary=True)}"
    return f"可以备份，备份后剩余 {format_size(remaining, binary=True)}"


def main():
    # 两块候选备份盘的空闲空间分别以十进制和二进制单位标注。
    archives = ["3.5 GiB", "768 MiB", "256 MiB"]
    targets = {"备份盘 A": "5 GB", "备份盘 B": "5 GiB"}
    backup_bytes = sum(parse_size(size) for size in archives)
    reserve_bytes = parse_size("512 MiB")

    print("归档总量", format_size(backup_bytes, binary=True))
    print("预留空间", format_size(reserve_bytes, binary=True))
    print("最低空闲空间", format_size(backup_bytes + reserve_bytes, binary=True))
    for name, available in targets.items():
        result = check_space(available, backup_bytes, reserve_bytes)
        print(f"{name}（空闲 {available}）{result}")


if __name__ == "__main__":
    main()
