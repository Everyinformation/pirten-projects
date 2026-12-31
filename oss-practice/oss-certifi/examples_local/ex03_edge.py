"""比较传入空字符串和省略参数时的行为。"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import certifi


if __name__ == "__main__":
    for func in (certifi.where, certifi.contents):
        try:
            func("")
        except TypeError as error:
            print(f'{func.__name__}("") 抛出 {type(error).__name__}')
        else:
            raise AssertionError(f"{func.__name__} 意外接受了空字符串")

    bundle = Path(certifi.where())
    pem = certifi.contents()
    if not pem or pem != bundle.read_text(encoding="ascii"):
        raise AssertionError("证书包为空或内容不一致")
    print("无参数调用成功，证书包非空且内容一致")
