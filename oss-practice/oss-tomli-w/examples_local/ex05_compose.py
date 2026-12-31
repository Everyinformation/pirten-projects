"""将 JSON 校准参数转换为 TOML，并用 tomllib 读回验证（Python 3.11+）。"""

from decimal import Decimal
import json
from pathlib import Path
import sys
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import tomli_w


if __name__ == "__main__":
    source = """
    {
        "calibration": {
            "gain": 1.0000000000000001,
            "offset": -0.00250
        }
    }
    """
    # 两次解析都直接使用 Decimal，避免先转换成二进制浮点数。
    config = json.loads(source, parse_float=Decimal)
    text = tomli_w.dumps(config)
    if tomllib.loads(text, parse_float=Decimal) != config:
        raise ValueError("转换后读回的校准参数与原配置不一致")
    print(text, end="")
