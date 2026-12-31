"""演示 @retry 如何在函数抛出异常后自动重试。"""

import sys
from itertools import count
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 tenacity。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tenacity import retry


def main():
    attempts = count(1)

    @retry
    def read_value():
        attempt = next(attempts)
        print(f"第 {attempt} 次尝试")
        if attempt < 3:
            raise RuntimeError("数据尚未就绪")
        return "读取成功"

    print(read_value())


if __name__ == "__main__":
    main()
