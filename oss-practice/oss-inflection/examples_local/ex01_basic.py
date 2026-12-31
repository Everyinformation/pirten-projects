"""演示英语名词单复数和标识符命名格式的转换。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入本地包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import inflection


if __name__ == "__main__":
    print('pluralize("child") ->', inflection.pluralize("child"))
    print('singularize("children") ->', inflection.singularize("children"))
    print('camelize("device_type") ->', inflection.camelize("device_type"))
    print('camelize("device_type", False) ->', inflection.camelize("device_type", False))
    print('underscore("DeviceType") ->', inflection.underscore("DeviceType"))
