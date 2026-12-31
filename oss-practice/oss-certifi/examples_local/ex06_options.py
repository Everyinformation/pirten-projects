"""比较 certifi 的默认输出、短选项、长选项和重复传入选项的行为。"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import certifi


def run_cli(*options):
    # 让 -m 从项目根目录加载 certifi，忽略 PYTHONPATH 和已安装的包。
    return subprocess.check_output(
        [sys.executable, "-B", "-E", "-S", "-m", "certifi", *options],
        cwd=ROOT,
        text=True,
    )


if __name__ == "__main__":
    path = Path(run_cli().rstrip("\n"))
    if path != Path(certifi.where()):
        raise RuntimeError("默认输出与 where() 不一致")
    print("默认输出路径（相对项目根目录）", path.relative_to(ROOT))

    short = run_cli("-c")
    long = run_cli("--contents")
    # 命令行用 print() 输出 PEM 文本，末尾会多一个换行符。
    if short != long or long != certifi.contents() + "\n":
        raise RuntimeError("命令行输出与 contents() 不一致")
    print("-c 与 --contents 输出相同，均与 contents() 加换行符一致")

    # 两种写法设置同一个布尔开关，重复传入也只输出一次。
    if run_cli("-c", "--contents") != short:
        raise RuntimeError("同时传入短、长选项时输出发生变化")
    print("同时传入 -c 和 --contents 只输出一次证书包")
    print("证书数量", short.count("-----BEGIN CERTIFICATE-----"))
