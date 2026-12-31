"""只在读到空字符串时重试，观察返回值和异常的不同处理方式。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 tenacity。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tenacity import RetryError, retry, retry_if_result, stop_after_attempt


@retry(retry=retry_if_result(lambda text: text == ""), stop=stop_after_attempt(2))
def read_text(source):
    # 每次尝试从同一个迭代器读取下一条模拟数据。
    value = next(source)
    if not isinstance(value, str):
        raise TypeError("输入必须是字符串")
    return value


def main():
    cases = [
        ("先空后有值", ["", "已就绪"]),
        ("连续为空", ["", ""]),
        ("特殊字符", ["中文 & <标签>\n"]),
        ("类型错误", [None]),
    ]
    for label, values in cases:
        try:
            result = read_text(iter(values))
        except RetryError as error:
            outcome = f"RetryError，最后返回 {error.last_attempt.result()!r}"
        except TypeError as error:
            outcome = f"TypeError，{error}"
        else:
            outcome = f"返回 {result!r}"
        print(f"{label}（尝试 {read_text.statistics['attempt_number']} 次）：{outcome}")


if __name__ == "__main__":
    main()
