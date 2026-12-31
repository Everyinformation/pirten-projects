# humanize

`humanize` 是一个支持多语言的 Python 工具库，要求 Python 3.11 或更高版本。它把数字、日期、时长、字节数和列表转换成便于阅读的文本，例如把 `12345` 写成 `12,345`。

## 公开 API

以下名称均可通过 `humanize` 直接访问，按 `humanize.__all__` 归类。

| 用途 | 名称 |
| --- | --- |
| 数字分组、大数缩写、数字拼写和序数 | `intcomma`、`intword`、`apnumber`、`ordinal` |
| 分数、科学计数法、国际单位制前缀和上下限显示 | `fractional`、`scientific`、`metric`、`clamp` |
| 日期和相对时间 | `naturalday`、`naturaldate`、`naturaltime` |
| 近似时长和精确时长 | `naturaldelta`、`precisedelta` |
| 文件大小 | `naturalsize` |
| 列表转自然语言 | `natural_list` |
| 切换语言和查询数字分隔符 | `activate`、`deactivate`、`decimal_separator`、`thousands_separator` |
| 版本信息 | `__version__` |

## 本地验证

当前源码缺少构建时由 `hatch-vcs` 生成的 `src/humanize/_version.py`，仅设置 `PYTHONPATH=src` 会报 `ModuleNotFoundError`。以下验证只在当前进程中临时提供版本号，使用源码中的 `intcomma`。

```bash
PYTHONPATH=src python3 -B - <<'PY'
import sys
from types import ModuleType

version = ModuleType("humanize._version")
version.__version__ = "0+local"
sys.modules[version.__name__] = version

import humanize
assert humanize.intcomma(12345) == "12,345"
PY
```

## 第 2 步 · intcomma

运行 `PYTHONPATH=src python3 -B examples_local/ex01_intcomma.py` 得到以下结果。

```text
intcomma(1_234_567) = '1,234,567'
intcomma(-12_345) = '-12,345'
intcomma(12_345.678) = '12,345.678'
intcomma(12_345.678, ndigits=2) = '12,345.68'
intcomma(12_345.6, ndigits=2) = '12,345.60'
```

默认情况下，整数部分从右向左每三位用逗号分隔，负号保留。省略 `ndigits` 时不固定位数，指定 `ndigits=2` 时小数部分舍入到两位，不足两位则补零。

## 第 3 步 · intword

运行 `PYTHONPATH=src python3 -B examples_local/ex02_intword.py` 得到以下结果。

```text
intword(1_000) = '1.0 thousand'
intword(1_234_567) = '1.2 million'
intword(1_000_000_000) = '1.0 billion'
intword(1_234_567, format='%.2f') = '1.23 million'
intword(1_234_567, format='%.3f') = '1.235 million'
```

`intword` 自动选择量级，千、百万、十亿分别对应 `thousand`、`million`、`billion`。默认格式 `%.1f` 保留一位小数，改用 `%.2f` 或 `%.3f` 可将缩放后的数值舍入到两位或三位小数。

## 第 4 步 · ordinal

运行 `PYTHONPATH=src python3 -B examples_local/ex03_ordinal.py`，18 个英文序数词均符合预期。

1. 先看末两位。若为 11、12 或 13，一律加 `th`，如 `11th`、`12th`、`13th`、`111th`。
2. 其余情况看个位。1、2、3 分别加 `st`、`nd`、`rd`，如 `21st`、`22nd`、`23rd`、`101st`。其他数字加 `th`，如 `4th`、`10th`。

## 第 5 步 · apnumber

运行 `PYTHONPATH=src python3 -B examples_local/ex04_apnumber.py`，0 到 12 的输出均符合预期。

| 输入 | 按输入顺序返回的字符串 |
| --- | --- |
| 0–9 | `zero`、`one`、`two`、`three`、`four`、`five`、`six`、`seven`、`eight`、`nine` |
| 10–12 | `10`、`11`、`12` |

在默认英文环境下，`apnumber` 将 0 到 9 拼写成单词，从 10 起保留阿拉伯数字。两种结果都是字符串。

## 第 6 步 · fractional

运行 `PYTHONPATH=src python3 -B examples_local/ex05_fractional.py`，四项输出均符合预期。

```text
0.5 → '1/2'
1.5 → '1 1/2'
2.25 → '2 1/4'
0.333 → '333/1000'
```

`1.5` 和 `2.25` 显示为带分数，整数部分与分数部分用空格隔开。`0.333` 是有限小数，分数表示为 `333/1000`，略小于 `1/3`。

## 第 7 步 · naturalsize

运行 `PYTHONPATH=src python3 -B examples_local/ex06_naturalsize.py` 得到以下结果。

| 字节数 | 默认 | binary=True |
| ---: | ---: | ---: |
| 1 | 1 Byte | 1 Byte |
| 512 | 512 Bytes | 512 Bytes |
| 1,000 | 1.0 kB | 1000 Bytes |
| 1,024 | 1.0 kB | 1.0 KiB |
| 1,000,000 | 1.0 MB | 976.6 KiB |
| 1,048,576 | 1.0 MB | 1.0 MiB |
| 1,000,000,000 | 1.0 GB | 953.7 MiB |
| 1,073,741,824 | 1.1 GB | 1.0 GiB |

默认按 1000 进位，使用 `kB`、`MB`、`GB`。`binary=True` 按 1024 进位，使用 `KiB`、`MiB`、`GiB`。因此 1000 字节已达到 1 kB，但还不足 1 KiB。

## 第 8 步 · natural_list

运行 `PYTHONPATH=src python3 -B examples_local/ex07_natural_list.py`，五组输出均符合预期。

```text
[] → ''
['A'] → 'A'
['A', 'B'] → 'A and B'
['A', 'B', 'C'] → 'A, B and C'
['A', 'B', 'C', 'D', 'E'] → 'A, B, C, D and E'
```

空列表返回空字符串，单个元素直接转成字符串。两个元素用 ` and ` 连接。三个及以上元素用逗号和空格分隔前面的各项，末项用 ` and ` 连接，`and` 前不加逗号。

## 第 9 步 · naturaldelta

运行 `PYTHONPATH=src python3 -B examples_local/ex08_naturaldelta.py`，六组输出均符合预期。

| 输入 | 输出 |
| --- | --- |
| `dt.timedelta(seconds=45)` | `45 seconds` |
| `dt.timedelta(minutes=5)` | `5 minutes` |
| `dt.timedelta(hours=1)` | `an hour` |
| `dt.timedelta(days=3)` | `3 days` |
| `dt.timedelta(days=61)` | `2 months` |
| `dt.timedelta(days=365)` | `a year` |

`naturaldelta` 只描述时长，不指明过去或未来。默认按每月 30.5 天估算月数，按每年 365 天计算整年数。

## 第 10 步 · naturaltime

运行 `PYTHONPATH=src python3 -B examples_local/ex09_naturaltime.py`，四组输出均符合预期。

| 时间差 | 过去（`now - delta`） | 未来（`now + delta`） |
| --- | --- | --- |
| 5 分钟 | `5 minutes ago` | `5 minutes from now` |
| 1 小时 | `an hour ago` | `an hour from now` |

用 `now = dt.datetime.now()` 获取一次当前时间，加减 `timedelta` 构造目标时间。`naturaltime` 将目标时间与 `when=now` 指定的同一基准比较，过去用 `ago`，未来用 `from now`。

## 第 11 步 · precisedelta

运行 `PYTHONPATH=src python3 -B examples_local/ex10_precisedelta.py`，用同一段时长（1 天 2 小时 3 分 30 秒 123 毫秒）对比四种设置。

| 参数 | 输出 |
| --- | --- |
| 默认 | `1 day, 2 hours, 3 minutes and 30.12 seconds` |
| `minimum_unit='minutes'` | `1 day, 2 hours and 3.50 minutes` |
| `minimum_unit='milliseconds'` | `1 day, 2 hours, 3 minutes, 30 seconds and 123 milliseconds` |
| `suppress=['days']` | `26 hours, 3 minutes and 30.12 seconds` |

`minimum_unit` 指定最小显示单位，默认为秒。设为分钟时，秒数折算到分钟的小数部分。设为毫秒时，123 毫秒单独列出。`suppress=['days']` 省略天数，把 1 天并入原来的 2 小时，合计 26 小时。

## 第 12 步 · naturalday 和 naturaldate

运行 `PYTHONPATH=src TZ=America/New_York python3 -B examples_local/ex11_naturalday.py`。示例用 `dt.date.today()` 获取本地日期，本次按纽约时间验证。

| 情形 | 日期 | naturalday | naturaldate |
| --- | --- | --- | --- |
| 今天 | 2026-12-28 | today | today |
| 昨天 | 2026-12-27 | yesterday | yesterday |
| 明天 | 2026-12-29 | tomorrow | tomorrow |
| 365 天后 | 2027-12-28 | Dec 28 | Dec 28 2027 |

两个函数对今天、昨天和明天的输出相同。其他日期默认显示月和日，距今天至少 153 天时，`naturaldate` 还会显示年份。

## 第 13 步 · intword 的量级选择与负数处理

`src/humanize/number.py` 中的 `intword` 按以下步骤处理整数。

1. 用 `float(value)` 检查数值是否有限，再用 `int(value)` 取整。若结果为负，先记下负号，用绝对值选择量级，最后补回负号。绝对值小于 1000 时直接返回带原符号的数字字符串。
2. 用 `bisect.bisect_right(powers, value) - 1` 找到不超过绝对值的最大阈值，在 `human_powers` 中按同一索引取单位。阈值从 `10**3` 到 `10**33` 每级乘 1000，最后一级是 `10**100`（`googol`）。
3. 将绝对值除以阈值，按 `format` 舍入（默认保留一位小数）。如果舍入结果恰好等于下一级与当前阈值的比值，就进一档并将数值设为 1。因此 `-999_999` 显示为 `-1.0 million`。

运行 `PYTHONPATH=src python3 -B examples_local/ex12_intword_edge.py`，结果如下。

```text
intword(-999) = '-999'
intword(-1_000) = '-1.0 thousand'
intword(-999_999) = '-1.0 million'
intword(10**33) = '1.0 decillion'
intword(10**36) = '1000.0 decillion'
intword(10**100) = '1.0 googol'
intword(-(10**101)) = '-10.0 googol'
intword(10**400) → OverflowError
```

`googol` 是最大的可用单位。整数 `10**400` 在最初转换为浮点数时就溢出，示例捕获并显示了该异常。

## 第 14 步 · metric 和 scientific

运行 `PYTHONPATH=src python3 -B examples_local/ex13_metric_scientific.py` 得到以下结果。

```text
metric(12_346, 'V') = '12.3 kV'
metric(12_346, 'V', precision=4) = '12.35 kV'
metric(0.00022, 'F') = '220 μF'
scientific(12_346) = '1.23 x 10⁴'
scientific(12_346, precision=4) = '1.2346 x 10⁴'
scientific(0.00022) = '2.20 x 10⁻⁴'
```

- `metric` 自动选择国际单位制前缀，如 `k`（千）和 `μ`（微）。`precision` 指定缩放后的目标有效数字位数，默认为 3。设为 4 时，`12.35` 共四位有效数字。
- `scientific` 使用科学计数法。`precision` 指定系数的小数位数，默认为 2。设为 4 时，`1.2346` 的小数点后有四位。

## 第 16 步 · 边界测试

运行 `PYTHONPATH=src python3 -B tests_local.py -v`，新增的 4 项边界测试和原有的 8 项测试全部通过。

- `natural_list([])` 返回空字符串 `''`。
- `fractional` 将整数 `-3`、`0`、`3` 分别转为 `'-3'`、`'0'`、`'3'`，不附加分母。
- `naturaldelta` 在默认精度下对 `0` 秒和 `dt.timedelta(0)` 都返回 `'a moment'`。
- `apnumber` 只拼写 0 到 9 的整数。两个端点分别返回 `'zero'` 和 `'nine'`，相邻的 `-1` 和 `10` 分别返回 `'-1'` 和 `'10'`。

## 第 17 步 · 总结

`humanize` 适合在文件列表、通知和仪表盘上展示数据。它能根据数值选择单位，用 `1.2 MB` 表示文件大小，用 `5 minutes ago` 表示上次更新时间。计算、排序和存储时应保留原始值，避免舍入丢失精度。

格式固定时，f-string 可以直接控制千位分隔、小数位数和列对齐。两者也可以搭配使用，让 `humanize` 选择单位，让 f-string 把简短描述和精确字节数放在一起。

```python
size = 1_234_567
print(f"{humanize.naturalsize(size)}（{size:,} 字节）")
# 1.2 MB（1,234,567 字节）
```
