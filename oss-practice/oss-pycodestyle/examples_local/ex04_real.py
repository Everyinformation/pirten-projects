"""模拟提交前批量检查一个小项目，并在修正示例后复查。"""

import sys
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory


def check_project(guide, directory):
    """打印问题位置和汇总。有问题返回 1，通过返回 0。"""
    guide.init_report()  # 每次检查独立计数
    report = guide.check_files([directory])
    files = report.counters["files"]
    errors = report.get_count("E")
    warnings = report.get_count("W")
    print(f"检查了 {files} 个文件，发现 {errors} 个错误、{warnings} 个警告。")
    return 1 if report.total_errors else 0


def main():
    # 使用项目根目录的 pycodestyle.py，跳过个人配置。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import pycodestyle
    pycodestyle.USER_CONFIG = None
    guide = pycodestyle.StyleGuide()

    # 只在临时目录中创建和改写示例文件。
    with TemporaryDirectory() as tmp, chdir(tmp):
        Path("shop").mkdir()
        pricing = Path("shop/pricing.py")
        cart = Path("shop/cart.py")
        pricing.write_text(
            "def subtotal(price,quantity):\n"
            "    return price * quantity\n",
            encoding="utf-8",
        )
        cart.write_text(
            "from .pricing import subtotal\n\n\n"
            "total=subtotal(20, 3)  \n",
            encoding="utf-8",
        )

        print("提交前检查")
        status = check_project(guide, "shop")
        if status == 0:
            return status

        # 模拟开发者修正代码，pycodestyle 只负责检查。
        pricing.write_text(
            "def subtotal(price, quantity):\n"
            "    return price * quantity\n",
            encoding="utf-8",
        )
        cart.write_text(
            "from .pricing import subtotal\n\n\n"
            "total = subtotal(20, 3)\n",
            encoding="utf-8",
        )
        print("修正后复查")
        return check_project(guide, "shop")


if __name__ == "__main__":
    sys.exit(main())
