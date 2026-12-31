"""解码 UTF-8 商品名，用 Unicode 规范化后的文本查找原始名称。"""

import sys
from pathlib import Path
from unicodedata import normalize

# 直接运行脚本时，优先导入项目根目录下的 returns。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from returns.converters import maybe_to_result
from returns.maybe import Maybe
from returns.result import Failure, Result, safe


def lookup_key(name: str) -> str:
    return normalize('NFKC', name).strip().casefold()


# 目录和输入使用相同的匹配规则，展示时保留目录中的原始拼写。
PRODUCTS = ('A4 笔记本', 'Café 咖啡豆', '绿茶🍵')
CATALOG = {lookup_key(name): name for name in PRODUCTS}


@safe(exceptions=(UnicodeDecodeError,))
def decode_name(raw: bytes) -> str:
    return raw.decode('utf-8')


def find_product(key: str) -> Result[str, str]:
    if not key:
        return Failure('商品名为空')
    match = Maybe.from_optional(CATALOG.get(key))
    return maybe_to_result(match, default_error='未找到商品')


def lookup(raw: bytes) -> Result[str, str]:
    return (
        decode_name(raw)
        .alt(lambda exc: f'UTF-8 解码失败，字节偏移 {exc.start}')
        .map(lookup_key)
        .bind(find_product)
    )


if __name__ == '__main__':
    for text in (
        'ａ４\u3000笔记本',  # 全角字母、数字和空格
        'Cafe\u0301 咖啡豆',  # e 后跟组合重音符
        '绿茶🍵',
        '綠茶🍵',
        '\u3000',
    ):
        print(f'{text!r} → {lookup(text.encode("utf-8"))}')

    damaged = '茶'.encode('utf-8') + b'\xff'
    print('“茶”后附加非法字节 →', lookup(damaged))
