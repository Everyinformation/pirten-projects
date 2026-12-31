"""通过 parse_float 回调将有限浮点数解析为精确分数。"""

from fractions import Fraction
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import tomli


def parse_fraction(text):
    # 无穷大和 NaN 无法用分数表示，保留为 float。
    if text.lstrip("+-") in {"inf", "nan"}:
        return float(text)
    return Fraction(text.replace("_", ""))


def main():
    text = """
    weights = [0.1_0, 2e-1]
    limit = +inf
    count = 2
    """
    config = tomli.loads(text, parse_float=parse_fraction)
    weights = config["weights"]
    assert weights == [Fraction(1, 10), Fraction(1, 5)]
    assert config["limit"] == float("inf")
    assert isinstance(config["count"], int)

    print("权重", *weights)
    print("权重之和", sum(weights))
    print("上限", config["limit"])
    print("数量", config["count"], type(config["count"]).__name__)


if __name__ == "__main__":
    main()
