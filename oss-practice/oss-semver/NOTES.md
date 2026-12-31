# semver 学习笔记

## 解决什么问题

`semver` 按 SemVer 2.0.0 规则解析、校验、比较和递增版本号。直接按字符串排序会把 `1.10.0` 排在 `1.9.0` 前面，按版本号比较则能识别出次版本号 10 大于 9。

版本号的基本格式是 `MAJOR.MINOR.PATCH`。不兼容的 API 变更递增主版本号，向后兼容的功能新增递增次版本号，向后兼容的问题修复递增修订号。还可附加预发布标识和构建元数据，如 `1.2.3-rc.1+build.4`。前三段相同时，预发布版低于正式版，构建元数据不影响比较结果。

## 公开 API

### 核心类 `semver.Version`

`VersionInfo` 是 `Version` 的兼容别名。以下用 `v` 表示一个版本对象。

| 接口 | 用途 |
| --- | --- |
| `Version(major, minor=0, patch=0, prerelease=None, build=None)` | 按字段构造对象。五个同名属性只读，字段名按顺序列在 `Version.NAMES` 中。 |
| `Version.parse(version, optional_minor_and_patch=False)` | 将版本字符串解析为对象。默认要求完整三段，开启可选参数后可将缺失的次版本号和修订号补零。格式错误或超过 `Version.MAX_LENGTH`（255 个字符）时抛出 `ValueError`。 |
| `Version.is_valid(version)` | 按默认的三段格式校验字符串或 UTF-8 字节输入，返回布尔值。传入 `None` 等不支持的类型会抛出 `TypeError`。 |
| `v.compare(other)` | 低于、等于、高于对方时分别返回 `-1`、`0`、`1`。版本对象之间也可直接使用比较运算符。 |
| `v.match(match_expr)` | 判断是否满足单个条件，支持 `<`、`<=`、`>`、`>=`、`==`、`!=`，省略运算符时按相等判断。 |
| `v.is_compatible(other)` | 判断另一个 `Version` 是否与当前版本兼容。主版本号须相同，次版本号不能降低，预发布标识的优先级须相同。主版本号为 0 时，次版本号和修订号也须相同。 |
| `v.bump_major()`、`v.bump_minor()`、`v.bump_patch()` | 递增指定数字段，将更低位归零并移除预发布标识和构建元数据。 |
| `v.bump_prerelease(token="rc", bump_when_empty=False)`、`v.bump_build(token="build")` | 创建或递增预发布标识、构建标识。 |
| `v.next_version(part, prerelease_token="rc")` | 考虑预发布状态，计算下一个版本。可选字段为 `major`、`minor`、`patch`、`prerelease`。 |
| `v.replace(**parts)`、`v.finalize_version()` | 前者替换指定字段，后者移除预发布标识和构建元数据。 |
| `str(v)`、`v.to_tuple()`、`v.to_dict()` | 转为版本字符串、五元组或字典。对象也支持迭代、索引、切片和哈希。 |

修改版本的方法都返回新对象，原对象保持不变。例如，预发布版转为正式版和直接递增修订号会得到不同结果。

```python
from semver import Version

v = Version.parse("1.2.3-rc.1+build.4")
v.match("<1.2.3")             # True
str(v.next_version("patch"))  # '1.2.3'
str(v.bump_patch())           # '1.2.4'
```

### 包级兼容函数

`src/semver/__init__.py` 的 `__all__` 仍导出以下函数。根据 `_deprecated.py`，README 示例中的 `semver.compare` 标记为待弃用（`PendingDeprecationWarning`），其余包级函数均已弃用。新代码优先使用下表右栏的写法。

| `semver` 包级函数 | 推荐写法 |
| --- | --- |
| `parse(s)`、`parse_version_info(s)` | 前者用 `Version.parse(s).to_dict()` 获取字典，后者用 `Version.parse(s)` 获取对象。 |
| `compare(a, b)`、`match(s, expr)` | `Version.parse(a).compare(b)`、`Version.parse(s).match(expr)` |
| `max_ver(a, b)`、`min_ver(a, b)` | 对版本字符串使用 `max(a, b, key=Version.parse)` 或 `min(a, b, key=Version.parse)`。 |
| `format_version(...)` | `str(Version(...))` |
| `bump_major`、`bump_minor`、`bump_patch`、`bump_prerelease`、`bump_build`、`finalize_version`、`replace` | 调用版本对象的同名方法。需要旧接口的字符串结果时，再用 `str()` 转换。 |
| `cmd_bump`、`cmd_check`、`cmd_compare`、`cmd_nextver`、`createparser`、`process`、`main` | 使用 `semver.cli` 下的同名函数。 |

### 命令行与包元数据

- `python -m semver` 和 `pysemver` 提供 `check`、`compare`、`bump`、`nextver` 四个子命令。
- `__version__` 表示库版本（3.2.2），`SEMVER_SPEC_VERSION` 表示规范版本（2.0.0）。其他公开元数据字段有 `__description__`、`__author__`、`__author_email__`、`__maintainer__`、`__maintainer_email__`。

## 示例 01 · 基本用法

在仓库根目录运行 `python3 -I -B -S examples_local/ex01_basic.py`。脚本从本仓库的 `src/semver` 导入 `Version`，用 `parse()` 解析版本，调用 `match()` 检查条件，再用 `bump_patch()` 生成新版本。

### 实际输出

```text
版本号 1.2.3
主版本号、次版本号、修订号 1 2 3
满足 >=1.2.0 True
递增修订号后 1.2.4
新版本高于原版本 True
原版本仍为 1.2.3
```

## 示例 02 · 从简写版本号推算预发布版和正式版

在仓库根目录运行 `python3 -I -B -S examples_local/ex02_more.py`。

`Version.parse("2.4")` 默认要求三段数字。传入 `optional_minor_and_patch=True` 后，缺少的修订号会补为 0。接着，`current.next_version("prerelease", prerelease_token="beta")` 将修订号从 0 增至 1，并添加 `beta.1`。此时调用 `beta.next_version("patch")` 会去掉预发布标识，保留修订号 1。

### 实际输出

```text
默认解析 2.4 失败（ValueError），缺少修订号
补全后的版本 2.4.0
下一个预发布版 2.4.1-beta.1
对应的正式版 2.4.1
```

## 示例 03 · 版本号解析的边界情况

在仓库根目录运行 `python3 -I -B -S examples_local/ex03_edge.py`。

`Version.parse()` 遇到空字符串、末尾换行或预发布标识中的下划线时会抛出 `ValueError`。传入 `None` 则会因类型错误抛出 `TypeError`。示例逐项捕获异常，用 `!r` 显示空字符串和换行符。

前导零是否合法取决于所在位置。主版本号、次版本号、修订号和纯数字预发布标识都禁止多余的前导零，因此 `-rc.01` 无效。构建元数据允许保留前导零，因此 `+build.01` 有效。

### 实际输出

```text
'' -> ValueError
'1.2.3\n' -> ValueError
'1.2.3-rc_1' -> ValueError
'01.2.3' -> ValueError
'1.2.3-rc.01' -> ValueError
'1.2.3-rc.1+build.01' -> 解析成功，版本为 1.2.3-rc.1+build.01
None -> TypeError
```

## 示例 04 · 为项目依赖选择升级版本

在仓库根目录运行 `python3 -I -B -S examples_local/ex04_real.py`。

假设项目正在使用某个依赖的 `1.9.0` 版，只接受同一主版本下更新的正式版。脚本用本地列表模拟发布记录，用 `Version.parse()` 解析标签，跳过 `latest`、旧版 `1.8.4`、预发布版 `1.11.0-rc.1` 和跨主版本的 `2.0.0`。

对剩余的 `Version` 对象调用 `sorted()`，次版本号 10 排在 9 之后，因此推荐 `1.10.0`。脚本只给出建议，不安装依赖。

### 实际输出

```text
当前版本 1.9.0
本地发布列表 1.10.0 2.0.0 1.9.1 1.11.0-rc.1 1.8.4 latest
可升级的正式版 1.9.1 1.10.0
建议升级到 1.10.0
```

## 示例 05 · 用 CSV 清单检查依赖的最低版本

在仓库根目录运行 `python3 -I -B -S examples_local/ex05_compose.py`。

脚本用标准库 `io.StringIO` 将内置的模拟清单作为文本流交给 `csv.DictReader`。每行按列名读取当前版本和最低版本，用 `Version.parse()` 分别解析，再用 `installed < minimum` 筛出需要升级的依赖。

`parser` 的次版本号 9 小于 10，`renderer` 的预发布版低于同版本号的正式版。两者都需要升级。`storage` 的构建元数据 `+build.7` 不影响比较，因此恰好满足最低要求。

### 实际输出

```text
parser  当前 1.9.0  最低 1.10.0  需要升级
renderer  当前 2.0.0-rc.1  最低 2.0.0  需要升级
storage  当前 3.1.0+build.7  最低 3.1.0  符合要求
logger  当前 1.5.0  最低 1.4.2  符合要求
需要升级的依赖共 2 个 parser renderer
```

## 示例 06 · 控制预发布版的修订号和前缀

在仓库根目录运行 `python3 -I -B -S examples_local/ex06_options.py`。

从正式版 `1.2.3` 调用 `bump_prerelease()`，默认得到的 `1.2.3-rc.1` 比原版本低。要为下一次补丁发布生成候选版，可设置 `bump_when_empty=True`，先把修订号升到 4。已有 `rc.1` 时，再次使用该选项只会把它递增为 `rc.2`。

示例中的三次 `token` 对比都从 `1.2.3` 开始，并设置了 `bump_when_empty=True`。`token=None` 使用默认前缀 `rc`，`token=""` 生成纯数字标识，`token="beta"` 则生成 `beta.1`。

### 实际输出

```text
默认设置 1.2.3-rc.1 > 1.2.3 为 False
bump_when_empty=True 1.2.4-rc.1 > 1.2.3 为 True
token=None -> 1.2.4-rc.1
token='' -> 1.2.4-1
token='beta' -> 1.2.4-beta.1
再次设置 bump_when_empty=True 1.2.4-rc.1 -> 1.2.4-rc.2
```

## 示例 07 · 中文标识、全角数字与 UTF-8 输入

在仓库根目录运行 `python3 -I -B -S examples_local/ex07_unicode.py`。

`Version.is_valid()` 对字符串和对应的 UTF-8 字节给出相同结果。解析器先解码字节，再检查版本号语法。数字段要求 ASCII 数字，预发布和构建标识的每一段只允许 ASCII 字母、数字和连字符。因此，中文可以放在发布说明中，放进版本号会导致校验失败。

示例用标准库 `unicodedata.normalize("NFKC", fullwidth)` 把全角数字转换为半角数字，再调用 `Version.parse(normalized)`。这一步由示例显式执行，`semver` 本身不会自动规范化输入。

### 实际输出

```text
版本校验结果（同一文本分别以 str 和 UTF-8 bytes 传入）
1.2.3-rc.1+build.4  str=True  bytes=True
1.2.3-候选.1  str=False  bytes=False
1.2.3+构建.4  str=False  bytes=False
１.２.３  str=False  bytes=False
全角数字经 NFKC 规范化后  １.２.３ -> 1.2.3
中文发布说明  候选版本 1.2.3-rc.1
```

## 常见坑

| 容易踩坑的地方 | 建议做法 |
| --- | --- |
| 忽略 `bump_patch()` 的返回值（示例 01） | 用 `updated = version.bump_patch()` 接收新对象。原来的 `version` 仍是 `1.2.3`。 |
| 把多个条件写进一次 `match()`（示例 01） | `v.match(">=1.0.0,<2.0.0")` 会抛出 `ValueError`。检查区间可用 `v.match(">=1.0.0") and v.match("<2.0.0")`。 |
| 先用 `is_valid()` 过滤允许简写的输入（示例 02、03） | `Version.is_valid("2.4")` 返回 `False`。若允许简写，直接用 `Version.parse(s, optional_minor_and_patch=True)`，并分别处理格式错误和类型错误。 |
| 按字符串选最新版（示例 04） | 对合法版本字符串用 `max(labels, key=Version.parse)`。若列表含有 `latest` 等标签，先按示例过滤，避免解析失败。 |
| 用版本相等判断是否为同一次构建（示例 05） | `1.2.3+build.1` 和 `1.2.3+build.2` 解析后比较相等。要区分构建，可比较两个对象的 `to_tuple()`，其中包含 `build` 字段。 |
| 从正式版创建预发布版后，版本优先级反而降低（示例 06） | 要生成下一修订号的候选版，用 `bump_prerelease(bump_when_empty=True)`。已有预发布标识时，该参数不会再次提升修订号。 |
| 以为转成 UTF-8 字节就能使用中文标识（示例 07） | 编码不会改变允许的字符范围。可用 `1.2.3-rc.1` 表示版本，把“候选版本”放在展示文本中。 |

## 内部实现

版本处理逻辑集中在 [version.py](src/semver/version.py) 的 `Version` 类中。[命令行](src/semver/cli.py)和[包级兼容函数](src/semver/_deprecated.py)都复用这个类。例如，旧接口 `semver.parse(s)` 先调用 `Version.parse(s)`，再用 `to_dict()` 把结果转成字典。

### 版本对象如何存储五个字段

[`__slots__`](src/semver/version.py#L116) 固定了五个存储位置。以 `1.2.3-rc.2+build.4` 为例，`_major`、`_minor`、`_patch` 保存整数 `1`、`2`、`3`，`_prerelease` 和 `_build` 分别保存字符串 `"rc.2"` 和 `"build.4"`。解析时缺失的后两项用 `None` 表示。

`NAMES` 从槽名去掉开头的下划线得到。公开属性的赋值方法会抛出 `AttributeError`。`to_tuple()` 和 `to_dict()` 按字段顺序生成五元组和字典，迭代与索引复用五元组。[`replace()`](src/semver/version.py#L971) 在新字典上更新指定字段，再调用 `type(self)(**version)` 构造同类型的新对象，原对象保持不变。

### 从文本到对象

1. [`parse()`](src/semver/version.py#L901) 将 `memoryview` 转成字节，按 UTF-8 解码 `bytes` 和 `bytearray`，并检查文本是否超过 `MAX_LENGTH`（255 个字符）。
2. 严格模式下，若可选的 Rust 后端可用，先尝试由它拆分字段。后端不可用或抛出 `ValueError` 时，走 Python 正则解析。允许省略次版本号和修订号时直接走正则解析。
3. Python 路径从同一个模板预编译两套正则。严格模式要求三段数字，简写模式允许省略末尾的一段或两段。`match.groupdict()` 提取五个命名分组，缺失的次版本号和修订号补零，再交给 [`__init__()`](src/semver/version.py#L177) 转换数字、检查非负性及包含分隔符的总长度。

完整版本字符串的语法校验发生在解析阶段。例如，`Version.parse("01.2.3")` 会拒绝前导零，直接构造 `Version("01", 2, 3)` 则会把 `"01"` 转为整数 1。`is_valid()` 调用 `parse()`，只把 `ValueError` 转成 `False`，因此传入 `None` 仍会抛出 `TypeError`。

### 比较、匹配与哈希

[`compare()`](src/semver/version.py#L580) 先将字符串或容器转换成版本对象，再按主版本号、次版本号、修订号依次比较，遇到差异就返回。两个对象都是 `Version` 本身时直接读取槽位，涉及子类时通过公开属性取值，以保留子类重写的行为。

前三段相同时，正式版优先级高于预发布版。两个预发布版由 [`_nat_cmp()`](src/semver/version.py#L311) 按点拆分，逐段比较 [`_prerelease_key()`](src/semver/version.py#L296) 生成的三元组。

| 标识 | 比较键 | 排序依据 |
| --- | --- | --- |
| `2` | `(0, 1, "2")` | 纯数字标识排在非纯数字标识之前 |
| `10` | `(0, 2, "10")` | 数字去掉前导零后先比位数，再比同长度的数字文本 |
| `rc` | `(1, 0, "rc")` | 非纯数字标识按字典序比较 |

若所有共有段都相等，段数较少的一方排在前面。因此同一修订号下有 `rc < rc.2 < rc.10`。构建元数据不参与比较。[`__hash__()`](src/semver/version.py#L812) 也忽略它，并复用预发布比较键，所以仅构建元数据不同的两个版本在集合中会合并。

[`match()`](src/semver/version.py#L846) 拆出运算符和目标版本，再查表判断 `compare()` 的返回值是否符合条件。例如，`>=` 接受 `(0, 1)`，`!=` 接受 `(-1, 1)`，省略运算符时按 `==` 处理。

### 版本递增的分支

- `bump_major()`、`bump_minor()` 和 `bump_patch()` 构造新对象，只传入需要保留的高位和加一后的字段。其余数字段由构造函数默认补零，预发布标识和构建元数据随之清空。
- [`_increment_prerelease()`](src/semver/version.py#L409) 检查按点拆分后的末段。末段全是数字时加一，如 `rc.2 → rc.3`，否则追加 `.0`，如 `rc2 → rc2.0`。构建标识使用 `_increment_string()` 查找最后一串连续数字，如 `ci9.linux → ci10.linux`。找不到数字时，`bump_build()` 追加 `.0`。
- [`next_version()`](src/semver/version.py#L634) 先判断能否直接转为正式版。例如，从 `1.2.3-rc.2+build.4` 调用 `next_version("patch")` 会清除两个可选字段，得到 `1.2.3`。直接调用 `bump_patch()` 则得到 `1.2.4`。切换预发布前缀时，如果候选版本的优先级没有提高，算法会先递增修订号，例如从 `1.2.3-rc.2` 切换到 `alpha` 会得到 `1.2.4-alpha.1`。

## 本地测试与示例运行汇总

在仓库根目录使用 Python 3.12.3 离线运行，已确认测试和示例均从本仓库的 `src/semver` 导入。

| 检查项 | 运行结果 |
| --- | --- |
| `test_local.py` 全部单元测试 | 40 个测试全部通过，0 失败、0 错误、0 跳过。版本优先级测试包含 28 组子用例。 |
| `examples_local/` 中的示例 01 至 07 | 7 个脚本均以状态码 0 退出，标准错误为空。 |
| 示例输出核对 | 共 39 行标准输出，逐一与本笔记各示例的“实际输出”比对，全部一致。 |

本次无需修复。测试数按 `unittest` 的测试方法统计，子用例不单独计数。当前环境未安装 `pytest`，汇总不含仓库 `tests/` 下的原有测试。可在仓库根目录用以下命令重跑本地测试和示例。

```bash
python3 -I -B -S test_local.py -v
for script in examples_local/*.py; do
    python3 -I -B -S "$script"
done
```

## 总结与适用场景

处理遵循 SemVer 2.0.0 的版本号时，先用 `Version.parse()` 把输入解析成对象，再比较、筛选或递增，最后用 `str()` 输出。选择升级目标前要先确定项目的发布规则。例如，`2.0.0` 高于 `1.10.0`，但示例 04 限定了主版本号，因此仍推荐 `1.10.0`。

| 场景 | 实现方法 | 参考示例 |
| --- | --- | --- |
| 校验发布标签 | 用 `is_valid()` 快速判断格式。需要读取字段或区分异常时用 `parse()`。仅在项目允许简写时开启补零选项。 | 01、02、03、07 |
| 筛选依赖升级候选 | 先排除无效标签，再按项目要求筛选主版本号、预发布状态和最低版本，最后按 `Version` 排序。 | 04、05 |
| 准备候选版与正式版 | 从正式版调用 `next_version("prerelease")` 生成下一修订号的候选版，再调用 `next_version("patch")` 转正。例如 `1.2.3 → 1.2.4-rc.1 → 1.2.4`。 | 02、06 |

### 使用限制

- `match()` 每次只检查一个比较条件。简单区间可组合两次判断。处理 Python 包的 PEP 440 版本和依赖约束时，应使用支持该规范的工具。
- `is_compatible()` 只依据版本字段判断兼容性。升级是否影响实际调用，还需用项目测试验证。
- 构建元数据不参与版本排序。需要追踪不同构建产物时，应保留完整版本字符串或单独记录 `build` 字段。
