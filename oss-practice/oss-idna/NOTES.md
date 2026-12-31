# idna 学习笔记

## 解决什么问题

`idna` 按 IDNA 2008 规则，在用户可读的 Unicode 域名和 DNS 可用的 ASCII 形式之间双向转换。它只处理域名，不解析完整 URL，也不发起 DNS 查询。

域名中由点分隔的每一段称为标签。例如，`例子.测试` 有两个标签。编码时，库先校验 Unicode 标签（U-label），再用 Punycode 编码并加上 `xn--` 前缀，得到 ASCII 兼容标签（A-label）。合法的普通 ASCII 标签可以直接保留。可选的 UTS #46 映射能在转换前统一大小写、全角字符等输入差异。

```python
import idna

ascii_name = idna.encode("例子.测试")
assert ascii_name == b"xn--fsqu00a.xn--0zwm56d"
assert idna.decode(ascii_name) == "例子.测试"
assert idna.uts46_remap("ＥＸＡＭＰＬＥ。测试") == "example.测试"
```

## 顶层公开 API

以下按 [`idna/__init__.py`](idna/__init__.py) 的 `__all__` 列出全部 21 项，省略 `idna.` 前缀。

### 域名与单个标签

| 调用 | 用途 |
| --- | --- |
| `encode(s, strict=False, uts46=False, std3_rules=False, transitional=False) -> bytes` | 逐标签编码，检查长度和双向文本规则，返回 ASCII 字节串。 |
| `decode(s, strict=False, uts46=False, std3_rules=False, display=False) -> str` | 逐标签解码，返回 Unicode 域名。 |
| `uts46_remap(domain, std3_rules=True, transitional=False) -> str` | 按 UTS #46 映射字符并返回 NFC 规范化文本。完整的域名校验仍需调用 `encode`。 |
| `alabel(label) -> bytes` | 将单个 Unicode 标签转为 ASCII 字节串，最多 63 字节。 |
| `ulabel(label) -> str` | 将单个标签转为 Unicode，检查 `xn--` 标签能否重新编码为规范形式。 |

- `encode` 和 `decode` 接受 `str`、`bytes` 或 `bytearray`，字节输入按 ASCII 读取。两者都保留域名末尾的点。
- `strict=True` 让分隔步骤只识别英文句点 `.`，默认还识别 `。`、`．` 和 `｡`。`uts46=True` 在分隔前启用映射，此时 `std3_rules` 控制是否限制映射后的 ASCII 字符。直接调用 `uts46_remap` 时该限制默认开启。
- `transitional=True` 已弃用，只会触发弃用警告。`decode(display=True)` 用于展示，解码失败的 `xn--` 标签会以小写形式保留，并跳过域名整体的双向文本检查。

### 校验与查询

| 调用 | 用途 |
| --- | --- |
| `check_label(label) -> None` | 综合检查非空、NFC、连字符、开头的组合标记、码点、上下文和双向文本规则。 |
| `check_nfc(label) -> None` | 要求输入已是 NFC 规范形式。 |
| `check_hyphen_ok(label) -> bool` | 禁止首尾连字符，以及第 3、4 位同时为连字符。 |
| `check_initial_combiner(label) -> bool` | 禁止以组合标记开头。 |
| `check_bidi(label, check_ltr=False) -> bool` | 检查双向文本规则。设为 `True` 时也检查纯从左到右的标签。 |
| `valid_contextj(label, pos) -> bool` | 判断指定位置的零宽连接符或非连接符是否符合上下文规则。 |
| `valid_contexto(label, pos, exception=False) -> bool` | 判断中点等其他受上下文限制的码点能否出现在该位置。 |
| `valid_label_length(label) -> bool` | 判断 `len(label)` 是否不超过 63。 |
| `valid_string_length(domain, trailing_dot) -> bool` | 判断域名长度是否不超过 253，含末尾点时上限为 254。 |
| `intranges_contain(int_, ranges) -> bool` | 用二分查找判断整数是否落在已编码的区间集合内。 |

`check_*` 校验失败时抛出异常，返回布尔值的检查通过时返回 `True`。两个上下文函数的 `pos` 从 0 开始。按 DNS 字节上限检查长度时，应传入编码后的 ASCII 字节串。

### 异常与版本

- `IDNAError` 继承自 `UnicodeError`，是转换错误的基类。可读取稳定的错误标识 `code`，能定位到字符时还可读取 `text`、`codepoint` 和从 1 开始的 `position`。
- 三个子类分别是 `IDNABidiError`（违反双向文本规则）、`InvalidCodepoint`（禁止使用的码点）和 `InvalidCodepointContext`（码点所在上下文不合法）。
- `__version__` 是库版本（3.22），`unicode_version` 是内置 Unicode 数据表版本（18.0.0）。

## 其他入口

- `python -m idna` 可用 `-e` 编码或 `-d` 解码。命令行默认开启 UTS #46，`--strict` 关闭映射，与 Python 函数的 `strict` 参数含义不同。
- `import idna.codec` 注册 Python 编解码器 `idna2008`，支持增量和流式处理。
- `idna.compat` 提供旧接口 `ToASCII` 和 `ToUnicode`，分别调用 `encode` 和 `decode`。`nameprep` 始终抛出 `NotImplementedError`。

## 示例 01 · 域名编码与解码

在项目根目录运行 [`examples_local/ex01_basic.py`](examples_local/ex01_basic.py)，实际输出如下。

```console
$ python3 -I -B -S examples_local/ex01_basic.py
原始域名 例子.测试
编码结果 b'xn--fsqu00a.xn--0zwm56d'
解码结果 例子.测试
```

`encode` 返回 ASCII 字节串（`bytes`），`decode` 返回 Unicode 字符串（`str`）。本例解码后的域名与原始输入一致。

## 示例 02 · UTS #46 兼容映射

在项目根目录运行 [`examples_local/ex02_more.py`](examples_local/ex02_more.py)，实际输出如下。

```console
$ python3 -I -B -S examples_local/ex02_more.py
原始域名 ＥＸＡＭＰＬＥ。测试
默认编码失败 disallowed_codepoint
映射结果 example.测试
启用映射后的编码 b'example.xn--0zwm56d'
```

默认的 `encode` 遇到全角字母 `Ｅ` 时抛出 `InvalidCodepoint`。启用 `uts46=True` 后，全角大写字母会映射为 ASCII 小写字母，`。` 会映射为 `.`。`std3_rules=True` 将映射结果中的 ASCII 字符限制为小写字母、数字、连字符和点。

本例的两种写法都显式启用了 STD3 规则。先调用 `idna.uts46_remap(domain, std3_rules=True)` 再用 `idna.encode(mapped)` 编码，与直接调用 `idna.encode(domain, uts46=True, std3_rules=True)` 得到的字节串相同。解码得到的是映射后的 `example.测试`。

## 示例 03 · 域名编码的边界情况

在项目根目录运行 [`examples_local/ex03_edge.py`](examples_local/ex03_edge.py)，实际输出如下。

```console
$ python3 -I -B -S examples_local/ex03_edge.py
末尾带点 b'example.test.'
单个标签编码成功 63 字节
空域名 IDNAError empty_domain
连续两个点 IDNAError empty_label
含下划线 InvalidCodepoint disallowed_codepoint
64 字节标签 IDNAError label_too_long
```

- `example.test.` 末尾的点表示 DNS 根，编码时保留。空字符串触发 `empty_domain`，而 `a..test` 的两个点之间缺少标签，触发 `empty_label`。
- `a_b.test` 中的下划线不符合 IDNA 规则。捕获基类 `IDNAError` 也能捕获其子类 `InvalidCodepoint`，可通过 `error.code` 判断具体原因。
- 单个标签编码后最多 63 字节。本例用 ASCII 字母 `a` 重复 63 次和 64 次，前者成功，后者触发 `label_too_long`。

## 示例 04 · 导入前整理网站域名清单

网站配置中可能同时出现中文域名、Punycode 和全角字符。[`examples_local/ex04_real.py`](examples_local/ex04_real.py) 用 5 行虚构的 `.test` 域名模拟一次批量导入，只在本地预览结果，不写入配置。

`prepare_domains` 先用 `strip()` 去掉每行两端的空白，跳过空行，再调用 `idna.encode(domain, uts46=True, std3_rules=True)`。遇到无效域名时，脚本报告原始行号和错误码，继续处理下一行。本例的配置允许省略末尾的根域点，因此脚本在编码成功后用 `removesuffix(".")` 去掉末尾的点，再按 ASCII 域名去重，保留首次出现的顺序。

在项目根目录运行，实际输出如下。

```console
$ python3 -I -B -S examples_local/ex04_real.py
第 2 行 xn--fsqu00a.TEST. 与第 1 行重复
第 3 行无效，跳过 bad..test（empty_label）
第 5 行 shop.test 与第 4 行重复
可写入配置的域名共 2 个
xn--fsqu00a.test
shop.test
```

`例子.test` 和 `xn--fsqu00a.TEST.` 归为同一项，`ＳＨＯＰ。test` 和 `shop.test` 也归为同一项。跳过含空标签的 `bad..test` 后，最终保留 2 个域名。

## 示例 05 · 与 urllib.parse 组合处理网址

[`examples_local/ex05_compose.py`](examples_local/ex05_compose.py) 用标准库的 `urlsplit` 拆分网址，调用 `idna.encode(parts.hostname, uts46=True)` 转换主机名。将返回的字节串用 `.decode("ascii")` 转成文本后，拼回端口，再用 `urlunsplit` 重组网址。整个过程只处理本地字符串。

在项目根目录运行，实际输出如下。

```console
$ python3 -I -B -S examples_local/ex05_compose.py
原始网址 https://例子.test:8443/docs?lang=zh#intro
ASCII 主机名 xn--fsqu00a.test
重组网址 https://xn--fsqu00a.test:8443/docs?lang=zh#intro
```

示例验证了主机名可用 `idna.decode` 还原为 `例子.test`，且重组后端口、路径、查询参数和片段均保持不变。

## 示例 06 · 严格分隔与展示模式

在项目根目录运行 [`examples_local/ex06_options.py`](examples_local/ex06_options.py)，实际输出如下。

```console
$ python3 -I -B -S examples_local/ex06_options.py
编码输入 例子。test
默认编码 b'xn--fsqu00a.test'
strict=True 编码失败 disallowed_codepoint
strict=True, uts46=True b'xn--fsqu00a.test'
解码输入 XN--.xn--fsqu00a.test
默认解码失败 invalid_alabel
display=True xn--.例子.test
```

- `encode` 默认把中文句号 `。` 识别为分隔符。`strict=True` 只按英文句点 `.` 拆分，因此中文句号留在标签中，校验失败。同时启用 `uts46=True` 时，映射先把 `。` 转成 `.`，编码就能成功。
- `decode` 默认遇到缺少 Punycode 内容的 `XN--` 就会报错。`display=True` 以小写形式保留该标签，同时将下一段 `xn--fsqu00a` 解码成 `例子`。这种结果只适合展示，不能据此判断域名有效。

## 示例 07 · 中文域名与拼音声调的 Unicode 规范化

[`examples_local/ex07_unicode.py`](examples_local/ex07_unicode.py) 用 `chá.茶.test` 对比两种写法。拼音中的 `á` 在 NFD（分解形式）下由 `a` 和组合重音符两个码点组成，在 NFC（组合形式）下是单个码点 `U+00E1`。两种写法看起来相同，脚本打印首个标签的码点来展示差别。

在项目根目录运行，实际输出如下。

```console
$ python3 -I -B -S examples_local/ex07_unicode.py
NFD chá U+0063 U+0068 U+0061 U+0301
NFC chá U+0063 U+0068 U+00E1
直接编码 NFD 失败 not_nfc
NFC 编码 b'xn--ch-nia.xn--cl1a.test'
解码结果 chá.茶.test
```

默认的 `idna.encode` 要求标签已经是 NFC 形式。先用 `unicodedata.normalize("NFC", domain)` 组合声调再编码，解码后就能得到 `chá.茶.test`。脚本也验证了本例中直接对分解形式使用 `uts46=True` 会得到相同的编码结果。

## 常见坑

| 现象 | 原因与处理 | 对照示例 |
| --- | --- | --- |
| 把中文域名转成 UTF-8 字节后再编码，收到 `invalid_ascii` | `idna.encode` 按 ASCII 读取字节输入。中文域名直接传 `str`。要把编码结果拼回网址，用 `.decode("ascii")` 得到 ASCII 文本，用 `idna.decode` 则会还原 Unicode 域名。 | 01、05 |
| `uts46_remap` 成功，编码仍报错 | 映射只处理字符。例如 `a..test` 映射后仍有空标签，`encode` 会报 `empty_label`。直接调用 `uts46_remap` 时 `std3_rules` 默认开启，`encode` 和 `decode` 则默认关闭，且仅在启用 `uts46` 时使用该参数。 | 02、03 |
| 标签只有 58 个字符，却报 `label_too_long` | 63 字节的上限包含 `xn--` 前缀。`"é" * 57` 编码后刚好 63 字节，再多一个就会超限。用 `alabel` 检查单个标签。 | 03 |
| `example.test.` 和 `example.test` 去重后仍有两项 | `encode` 保留末尾的点。若业务允许合并这两种写法，可在编码成功后去掉一个末尾点。提前用 `rstrip(".")` 会掩盖 `example.test..` 的空标签错误。 | 03、04 |
| 重组网址时端口丢失 | `urlsplit` 返回的 `hostname` 不含端口。示例只处理由域名和可选端口组成的 `netloc`，转换域名后单独拼回 `parts.port`。 | 05 |
| 开启 `strict=True` 后中文句号仍能通过 | 检查是否同时启用了 `uts46=True`。映射先把 `。` 变成 `.`，随后才按严格规则分隔。 | 06 |
| `display=True` 返回了文本，但其中仍有无效的 `xn--` 标签 | 展示模式会保留解码失败的 A-label。需要检查解码错误时使用默认的 `idna.decode`，并捕获 `idna.IDNAError`。 | 06 |
| 拼音看起来相同，其中一种写法报 `not_nfc` | 检查声调是否使用了组合字符。只需组合声调时用 `unicodedata.normalize("NFC", domain)`，还需要统一大小写和全角字符时可启用 `uts46=True`。 | 07 |

## 内部实现

### 沿着一个域名看编码流程

[`core.py`](idna/core.py) 中的 `encode` 负责整个域名，`alabel` 负责单个标签。以 `idna.encode("例子。test.", strict=True, uts46=True)` 为例，处理顺序解释了为什么开启严格分隔后，中文句号仍能被接受。

| 步骤 | 中间结果 | 实现要点 |
| --- | --- | --- |
| 兼容映射 | `"例子.test."` | `uts46_remap` 先把 `。` 映射为 `.`。 |
| 拆分标签 | `["例子", "test"]` | `strict=True` 使用 `split(".")`。移除最后一个空串并记录 `trailing_dot=True`，中间的空标签仍会报错。 |
| 逐个编码 | `[b"xn--fsqu00a", b"test"]` | `alabel` 校验并编码每段，分别检查 63 字节上限。 |
| 检查并拼接 | `b"xn--fsqu00a.test."` | `_check_bidi_domain` 检查整个域名的双向文本规则，再补回空段并用 `b".".join` 拼接。 |

长度检查分阶段进行。`encode` 和 `decode` 在映射前拒绝超过 1024 个字符的输入，拆分前再检查 254 个字符的上限。`encode` 还会检查最终 ASCII 结果，通常最多 253 字节，含末尾点时最多 254 字节。Punycode 可能让标签变长，因此只数原文字符无法判断结果能否放进 DNS 标签。

### Unicode 查表用到的两种数据结构

**压缩区间用于判断码点属于哪个集合。** [`idnadata.py`](idna/idnadata.py) 中的 `codepoint_classes`、`scripts`、`joining_types` 分别按有效性类别、文字系统和连接类型组织数据。每个字典值都是有序的整数元组。[`intranges.py`](idna/intranges.py) 用 `(start << 32) | end` 把左闭右开区间 `[start, end)` 打包成一个整数。

例如，`CONTEXTJ` 的唯一一项 `0x200C0000200E` 表示 `[0x200C, 0x200E)`，恰好包含 U+200C 和 U+200D。`intranges_contain` 用 `bisect_left` 查找 `cp << 32` 的插入位置，只需检查前一个区间是否覆盖 `cp`，或当前位置的区间是否从 `cp` 开始。若有 `r` 个区间，单次查询耗时为 `O(log r)`。

**UTS #46 映射需要同时查到操作和替换文本。** [`uts46data.py`](idna/uts46data.py) 用三个等长序列共享下标。整数数组 `uts46_starts` 存区间起点，字节串 `uts46_statuses` 存状态，元组 `uts46_replacements` 存替换字符串或 `None`。

- 纯 ASCII 输入直接转小写并按需检查 STD3。遇到非 ASCII 输入时，`uts46_remap` 才导入映射表。码点小于 256 时直接用码点作下标，其他码点用 `bisect_right(uts46_starts, cp) - 1` 找到不大于它的最后一个起点。
- 状态 `V` 和 `D` 保留原字符，`M` 替换，`I` 忽略，`X` 抛出 `InvalidCodepoint`。例如 U+3002（`。`）的状态为 `M`，替换文本为 `.`。
- 变量 `start` 标记尚未复制的连续原文。遇到替换或删除时才把前面的原文切片加入列表，最后拼接并做 NFC 规范化。按片段检查 STD3 还能把错误定位到原始输入中的字符。

### 标签校验与 Punycode 往返检查

`check_label` 拒绝空标签后，用预编译正则 `_ldh_label_re` 快速识别常见的 ASCII 标签。仅由小写字母、数字和连字符组成，且长度与连字符位置都合规的标签可直接通过。其余标签依次检查长度、NFC、连字符位置和开头的组合标记，再逐个查询码点类别。

| 类别 | 处理方法 |
| --- | --- |
| `PVALID` | 当前码点通过，继续检查下一个。 |
| `CONTEXTJ` | `valid_contextj` 检查前一个字符的组合类。对 U+200C，还可向两侧跳过透明字符，检查相邻字符的连接类型。 |
| `CONTEXTO` | `valid_contexto` 按码点选择规则。例如中点在 `l·l` 中合法，在 `a·b` 中触发 `InvalidCodepointContext`，错误位置为 2。 |
| 不属于以上集合 | 抛出 `InvalidCodepoint`，错误码为 `disallowed_codepoint`。 |

通过码点检查后，`check_bidi` 使用 `unicodedata.bidirectional` 获取字符方向。需要执行双向文本规则时，它根据首字符选择方向规则，用最后一个方向类别不为 `NSM`（非间距标记）的字符判断结尾是否合法。对于从右到左的标签，它还会检查欧洲数字（`EN`）与阿拉伯数字（`AN`）是否混用。

`alabel` 对非 ASCII 标签先调用 `check_label`，再用 Python 内置的 `punycode` 编解码器编码并加上 `xn--`。纯 ASCII 标签则交给 `ulabel` 验证，通过后保留原字节。这样，已编码的 A-label 也会接受检查。

`decode` 逐段调用 `ulabel`。对带 `xn--` 前缀的 ASCII 标签，`ulabel` 先转小写、去前缀并检查格式，再解码 Punycode。它把结果重新编码，与去掉前缀后的小写字节串比较，拒绝非规范写法，最后对还原的 Unicode 标签调用 `check_label`。

### 为什么增量编码会暂缓输出

只要域名中有一个标签包含方向类别为 `R`、`AL` 或 `AN` 的字符，`_check_bidi_domain` 就会对所有标签调用 `check_bidi(..., check_ltr=True)`。因此，后面的标签可能影响前面标签的有效性。

[`codec.py`](idna/codec.py) 中的 `IncrementalEncoder` 和 `IncrementalDecoder` 会缓存未读完的标签，并用 `_bidi_ready` 判断哪些完整标签可以立即输出。例如增量编码器先收到 `"123."` 时返回 `b""`。如果最后一段是 `"test"`，就能输出 `b"123.test"`。如果最后一段是希伯来字母 `א`，首段 `123` 就必须满足双向文本规则，数字开头会触发 `bidi_rule_1`。

## 本地测试与示例运行汇总（第 16 步）

使用 Python 3.12.3 在项目根目录离线运行，已确认测试和示例均从当前项目的 `idna/` 导入。

| 范围 | 运行结果 |
| --- | --- |
| `test_local.py` | 36 个测试全部通过，0 个失败，0 个错误，0 个跳过。 |
| `examples_local/` 中的示例 01 至 07 | 7 个脚本全部正常退出，实际输出与上文记录逐字一致。 |

示例中显示的错误码均来自预期的异常处理。本次没有需要修复的失败项。

复现命令如下。

```bash
python3 -I -B -S test_local.py -v
for script in examples_local/*.py; do
    python3 -I -B -S "$script" || exit 1
done
```

## 总结与适用场景

使用 `idna` 时，先确定是否允许改变输入的写法，再选择转换方向。需要保留原始拼写时，应单独保存原文。例如，`ＥＸＡＭＰＬＥ。测试` 启用 UTS #46 后再做编码和解码，得到的是 `example.测试`。

| 场景 | 推荐做法 | 示例 |
| --- | --- | --- |
| 校验配置中的完整域名 | 调用 `idna.encode(domain)` 检查标签和域名总长度。若只接受英文句点作为分隔符，设置 `strict=True` 并保持 `uts46=False`。 | 01、03、06 |
| 接收用户输入的中文或多语言域名 | 允许统一全角字符、大小写等写法时用 `uts46=True`。只需组合拼音声调时，先用 `unicodedata.normalize("NFC", domain)`。 | 02、07 |
| 批量导入并去重 | 采用统一的映射规则，以编码后的 ASCII 形式比较。按业务约定处理末尾点，逐行记录 `IDNAError.code`。 | 04 |
| 处理网址中的域名 | 用 `urlsplit` 提取域名，转换后将端口、路径、查询参数和片段拼回。 | 05 |
| 在界面中展示已有域名 | 用 `idna.decode` 还原 Unicode。需要保留无法解码的 `xn--` 标签时可用 `display=True`，校验和展示应分开处理。 | 06 |

单独处理某一段标签时可选 `alabel` 或 `ulabel`。校验完整域名时应把所有标签一起交给 `encode`，因为双向文本规则可能跨标签生效。编码成功只说明输入通过相应的格式和长度检查，无法证明域名已注册、能解析或对应网站可信。

### 最终测试结果（第 17 步）

在 Python 3.12.3 下离线运行，确认导入的是当前项目的 `idna/`。按测试方法计数，参数化子用例和重复运行均不另计。

| 范围 | 总数 | 通过 | 失败 | 跳过 | 未加载 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `test_local.py` | 36 | 36 | 0 | 0 | 0 |
| `tests/` | 6483 | 6465 | 0 | 1 | 17 |
| 合计 | 6519 | 6501 | 0 | 1 | 17 |

全量运行遇到 1 个模块导入错误。离线环境缺少 `hypothesis`，因此 [`test_idna_properties.py`](tests/test_idna_properties.py) 中的 17 个测试方法未能加载。复跑其余 6502 个测试时，6501 个通过，1 个因当前 Python 不满足禁用 GIL 的运行条件而跳过。
