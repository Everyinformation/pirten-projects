"""模拟机房温度监测，同一段持续高温只告警一次。"""

import sys
from pathlib import Path

# 优先导入本项目根目录下的 more_itertools。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from more_itertools import sliding_window


def high_temperature_alerts(readings, threshold=30):
    """连续三次达到阈值时报告第三次读数，降温后重新计数。"""
    active = False
    for window in sliding_window(readings, 3):
        hot = all(temp >= threshold for _, temp in window)
        if hot and not active:
            yield window[-1]
        active = hot


def main():
    # 每分钟采样一次，包含一次短时升温和两段持续高温。
    readings = [
        ('09:00', 28.5),
        ('09:01', 31.0),
        ('09:02', 29.0),
        ('09:03', 30.0),
        ('09:04', 31.5),
        ('09:05', 32.0),
        ('09:06', 32.5),
        ('09:07', 28.0),
        ('09:08', 30.5),
        ('09:09', 31.0),
        ('09:10', 31.5),
    ]
    for time, temp in high_temperature_alerts(readings):
        print(f'{time} 机房高温告警，当前温度 {temp:.1f} °C')


if __name__ == '__main__':
    main()
