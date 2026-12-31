"""用 constrained_batches 按消息字节数和条数分批。"""

import sys
from pathlib import Path


def utf8_size(message):
    return len(message.encode('utf-8'))


def main():
    # 优先导入本项目根目录下的 more_itertools。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from more_itertools import constrained_batches

    messages = ['OK', 'OK', 'OK', '高温', '恢复']
    batches = constrained_batches(messages, max_size=8)
    print('每批最多 8 个字符', list(batches))

    batches = constrained_batches(messages, max_size=8, get_len=utf8_size)
    print('每批最多 8 字节', list(batches))

    batches = constrained_batches(
        messages, max_size=8, get_len=utf8_size, max_count=2
    )
    print('每批最多 8 字节且最多 2 条', list(batches))

    # 单条“机房高温”占 12 字节，超过整批的大小限制。
    alerts = ['机房高温', '恢复']
    for strict in (True, False):
        batches = constrained_batches(
            alerts, max_size=8, get_len=utf8_size, strict=strict
        )
        try:
            print(f'strict={strict}', list(batches))
        except ValueError as exc:
            print(f'strict={strict}', type(exc).__name__, exc)


if __name__ == '__main__':
    main()
