"""演示固定重试间隔和最大尝试次数。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 tenacity。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tenacity import RetryError, retry, stop_after_attempt, wait_fixed


def report_wait(retry_state):
    delay = retry_state.next_action.sleep
    print(f"第 {retry_state.attempt_number} 次失败，等待 {delay:.1f} 秒后重试")


@retry(stop=stop_after_attempt(3), wait=wait_fixed(0.1), before_sleep=report_wait)
def read_value():
    raise RuntimeError("数据尚未就绪")


def main():
    try:
        read_value()
    except RetryError as error:
        last = error.last_attempt
        print(f"第 {last.attempt_number} 次失败，停止重试")
        print(f"最后一次异常：{last.exception()!r}")


if __name__ == "__main__":
    main()
