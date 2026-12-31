"""用自定义时长类型演示正则捕获组计数和延迟转换。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 parse。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import parse


def main():
    converted = []

    # (ms|s) 占用一个捕获组，声明组数让后面的匿名字段索引正确。
    @parse.with_pattern(r"\d+(ms|s)", regex_group_count=1)
    def to_milliseconds(text):
        converted.append(text)
        if text.lower().endswith("ms"):
            return int(text[:-2])
        return int(text[:-1]) * 1000

    parser = parse.compile(
        "delay={delay:Duration} retries={:d}",
        extra_types={"Duration": to_milliseconds},
    )
    log = "delay=250ms retries=2 | delay=3s retries=1"
    matches = list(parser.findall(log, evaluate_result=False))
    print(f"匹配 {len(matches)} 条，已调用转换函数 {len(converted)} 次")

    # 只对最后一条匹配执行类型转换。
    result = matches[-1].evaluate_result()
    print("实际转换的时长", converted)
    print(f"最后一条记录的延迟为 {result['delay']} 毫秒，重试 {result[0]} 次")


if __name__ == "__main__":
    main()
