"""离线整理网站配置中的域名清单，报告无效行和重复行。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入 idna。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import idna


def prepare_domains(lines: list[str]) -> list[str]:
    """按首次出现的顺序返回可写入配置的 ASCII 域名。"""
    first_seen: dict[str, int] = {}
    for number, line in enumerate(lines, start=1):
        domain = line.strip()
        if not domain:
            continue

        try:
            encoded = idna.encode(domain, uts46=True, std3_rules=True)
        except idna.IDNAError as error:
            print(f"第 {number} 行无效，跳过 {domain}（{error.code}）")
            continue

        # 本配置将带末尾点和不带末尾点的域名视为同一项。
        name = encoded.decode("ascii").removesuffix(".")
        if name in first_seen:
            print(f"第 {number} 行 {domain} 与第 {first_seen[name]} 行重复")
            continue
        first_seen[name] = number

    return list(first_seen)


def main() -> None:
    lines = [
        "例子.test",
        "xn--fsqu00a.TEST.",
        "bad..test",
        "ＳＨＯＰ。test",
        "shop.test",
    ]
    domains = prepare_domains(lines)
    print(f"可写入配置的域名共 {len(domains)} 个")
    for domain in domains:
        print(domain)

    assert domains == ["xn--fsqu00a.test", "shop.test"]


if __name__ == "__main__":
    main()
