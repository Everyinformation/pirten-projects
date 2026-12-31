# packaging 源码笔记

## 解决什么问题

构建工具、安装器和包索引需要对同一份包信息得出一致的结论。例如，`1.10` 比 `1.9` 新吗？某条依赖在 Python 3.11 上生效吗？某个 wheel 的兼容标签是否匹配目标环境？

[`packaging`](README.rst) 把 Python 打包规范中的这些规则实现为可复用的解析、校验和比较工具。上层工具负责求解整棵依赖树、下载和安装包。

## 读懂一条依赖声明

以 `demo[fast]>=1.2,<2; python_version >= "3.10"` 为例，分号右侧决定何时需要这个依赖，左侧指定包名、可选功能和允许的包版本。

下面用断言核对示例 01 的结果。在项目根目录启动 `python3 -I -B -S` 后运行这段代码，先将本地 `src/` 放到模块搜索路径首位。

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path("src").resolve()))

from packaging.requirements import Requirement
from packaging.version import Version

req = Requirement('demo[fast]>=1.2,<2; python_version >= "3.10"')
assert req.name == "demo" and req.extras == {"fast"}
assert req.marker is not None
assert req.marker.evaluate({"python_version": "3.11"})
assert Version("1.10") > Version("1.9")
assert Version("1.10") in req.specifier
assert list(req.specifier.filter(["1.1", "1.10", "2.0"])) == ["1.10"]
```

`Requirement` 把声明拆成字段。`Marker` 检查 Python 环境，`SpecifierSet` 检查候选包版本。`Version` 按数字比较发布段，所以次版本号 10 排在 9 之后。

### 示例 01 · 基本用法

在项目根目录运行 [`examples_local/ex01_basic.py`](examples_local/ex01_basic.py)。脚本从本地 `src/` 导入 `packaging`，并指定 Python 3.11 作为判断依赖条件的目标版本。

```bash
python3 -I -B -S examples_local/ex01_basic.py
```

**实际输出**

```text
1.10 比 1.9 新： True
包名： demo
可选功能： ['fast']
在 Python 3.11 下生效： True
版本约束： <2,>=1.2
1.10 满足约束： True
筛选结果： ['1.10']
```

`SpecifierSet` 输出时会对约束排序，因此 `>=1.2,<2` 显示为 `<2,>=1.2`。候选版本中，`1.1` 低于下限，`2.0` 恰好等于被排除的上限，只有 `1.10` 满足条件。

### 示例 02 · 用 `key` 和 `prereleases` 筛选发行记录

[`examples_local/ex02_more.py`](examples_local/ex02_more.py) 用 `SpecifierSet(">=1.2,<2")` 筛选两组候选记录。脚本用 `version_of = itemgetter("version")` 定义取值函数，再通过 `key=version_of` 让 `filter()` 读取字典中的版本号。返回的记录仍保留 `format` 字段，因此可以同时显示版本和分发格式。

在项目根目录运行以下命令。

```bash
python3 -I -B -S examples_local/ex02_more.py
```

**实际输出**

```text
候选版本： ['1.4', '1.5rc1', '2.0']
  prereleases=None -> ['1.4 (wheel)']
  prereleases=True -> ['1.4 (wheel)', '1.5rc1 (sdist)']
  prereleases=False -> ['1.4 (wheel)']
候选版本： ['1.5rc1', '2.0']
  prereleases=None -> ['1.5rc1 (sdist)']
  prereleases=True -> ['1.5rc1 (sdist)']
  prereleases=False -> []
```

两组只差一个满足约束的正式版 `1.4`。对本例的版本约束，`prereleases` 有三种行为。

- `None`（默认）优先保留满足约束的正式版。第二组中，正式版 `2.0` 被 `<2` 排除，因此会返回预发布版 `1.5rc1`。
- `True` 允许同时返回满足约束的正式版和预发布版。
- `False` 始终排除预发布版，因此第二组的结果为空。

### 示例 03 · 空输入、特殊字符与解析错误

在项目根目录运行 [`examples_local/ex03_edge.py`](examples_local/ex03_edge.py)。脚本分别捕获三种预期异常，让所有示例都能执行完。

```bash
python3 -I -B -S examples_local/ex03_edge.py
```

**实际输出**

```text
SpecifierSet('').filter(['1.0', '2.0']) -> ['1.0', '2.0']
SpecifierSet('>=2,<1').filter(['1.0', '2.0']) -> []
Version('') -> InvalidVersion: Invalid version: ''
Version('v1.0+Build_01') -> 1.0+build.1
包名 'Demo._-Pkg' -> demo-pkg
包名 'demo!pkg' -> InvalidName: name is invalid: 'demo!pkg'
InvalidRequirement: Expected comma between extra names
    demo[fast slow]>=1
              ^
```

- **空输入**在不同 API 中含义不同。`SpecifierSet("")` 没有限定版本范围，两个候选都通过。`Version("")` 缺少版本号，会引发 `InvalidVersion`。
- **矛盾约束** `>=2,<1` 的两条规则各自合法，但没有版本能同时满足它们，所以筛选结果为空。
- **特殊字符**的处理取决于字段。`Version` 去掉前缀 `v`，把本地版本段 `Build_01` 规范化为 `build.1`。`canonicalize_name(..., validate=True)` 将包名中连续的 `._-` 合并为一个 `-`，遇到 `!` 则引发 `InvalidName`。
- **依赖语法**要求多个可选功能用逗号分隔。`InvalidRequirement` 用 `^` 标出第二个名称的起点，正确写法是 `demo[fast,slow]>=1`。

### 示例 04 · 离线部署前检查 wheel 缓存

准备给一台运行 CPython 3.11 的 Windows x86-64 机器部署应用。[`examples_local/ex04_real.py`](examples_local/ex04_real.py) 用 7 个模拟的 wheel 文件名检查 3 条依赖，列出可用文件和仍需补齐的包。整个过程只分析文件名，无需下载或安装包。

在项目根目录运行以下命令。

```bash
python3 -I -B -S examples_local/ex04_real.py
```

**实际输出**

```text
部署目标：CPython 3.11 / Windows x86-64
data-kit>=1.8,<2 -> data_kit-1.10-cp311-cp311-win_amd64.whl
report-tools>=3 -> report_tools-3.1-py3-none-any.whl
image-core>=1 -> 缓存中没有兼容的 wheel
```

脚本用 `create_compatible_tags_selector()` 为目标环境创建一个可复用的选择器。`parse_wheel_filename()` 返回规范化包名、版本、构建标记和兼容标签。脚本按包名和版本分组，用 `canonicalize_name(req.name)` 查找对应的缓存记录，再按版本从高到低尝试满足约束的正式版。每次只把同一版本的文件交给选择器。

- `data-kit` 的 `2.0` 超出版本范围，`1.11` 只有 CPython 3.12 的构建。`1.10` 的两个文件都兼容，脚本优先选用 CPython 3.11 的 Windows 构建。
- `report-tools` 的 `py3-none-any` 标签表示通用的 Python 3 构建，符合目标环境。
- `image-core` 只有 Linux 构建，部署前还需补齐兼容的 wheel。

### 示例 05 · 组合 `tomllib`、`packaging` 和 `csv` 生成依赖报告

[`examples_local/ex05_compose.py`](examples_local/ex05_compose.py) 用标准库 `tomllib.loads()` 读取脚本内的模拟 `pyproject.toml`。进入循环前，脚本把 `requires-python` 解析为 `SpecifierSet`，把每条直接依赖解析为 `Requirement`，供四个目标环境共用。

循环中先检查目标 Python 版本。不满足要求时，脚本写出“跳过”并继续处理下一个目标。满足要求时，脚本保留无条件依赖，用 `Marker.evaluate_prepared()` 判断其余依赖是否生效，再用 `csv.writer` 输出该行。

脚本需要 Python 3.11 或更高版本来使用标准库 `tomllib`。报告中的 Python 版本是模拟的部署目标。在项目根目录运行以下命令。

```bash
python3 -I -B -S examples_local/ex05_compose.py
```

**实际输出**

```csv
Python,平台,符合版本要求,适用依赖名
3.9,linux,否,跳过
3.10,linux,是,"demo-core, tomli"
3.11,linux,是,demo-core
3.11,win32,是,"demo-core, colorama"
```

项目要求 Python 3.10 及以上，因此跳过 3.9。对比 Linux 下的 3.10 和 3.11 两行，升级到 3.11 后就不再需要 `tomli`。再对比两行 3.11 的结果，只有 Windows 目标需要 `colorama`。当一行有多个依赖时，`csv.writer` 会给含逗号的字段加上双引号，使每行都保持四列。

### 示例 06 · 版本和兼容标签的可选参数

在项目根目录运行 [`examples_local/ex06_options.py`](examples_local/ex06_options.py)，对比四个参数的默认行为和显式设置。

```bash
python3 -I -B -S examples_local/ex06_options.py
```

**实际输出**

```text
规范化 v1.4.0RC1
  默认 -> 1.4rc1
  strip_trailing_zero=False -> 1.4.0rc1
检查 >=1,<2，prereleases=False
  1.4.0rc1：默认 -> False，installed=True -> True
  2.1rc1：默认 -> False，installed=True -> False
解析 py3.py2-none-any
  默认 -> ['py2-none-any', 'py3-none-any']
  validate_order=True -> UnsortedTagsError
  limit=1 -> TooManyTagsError
```

- `canonicalize_version(..., strip_trailing_zero=False)` 保留发布段末尾的零。输入中的前缀 `v` 仍会被去掉，`RC` 仍会转成小写。
- `SpecifierSet.contains(..., installed=True)` 将候选版本视为已安装。即使约束集设置了 `prereleases=False`，范围内的 `1.4.0rc1` 也能通过。范围外的 `2.1rc1` 仍被排除。脚本无需查询本机安装的包。
- `parse_tag(..., validate_order=True)` 检查压缩标签各部分的排列顺序。`py3.py2` 应写成 `py2.py3`。默认解析结果是无序集合，示例为方便阅读对输出做了排序。
- `parse_tag(..., limit=1)` 最多允许展开一个标签。输入会展开成两个标签，因此触发 `TooManyTagsError`。脚本分别捕获并打印了两种预期异常的名称。

### 示例 07 · 中文元数据与发行包名称

[`examples_local/ex07_unicode.py`](examples_local/ex07_unicode.py) 用 `Metadata.from_raw()` 创建含中文摘要和多语言正文的元数据，通过 `as_rfc822().as_bytes()` 编码为 UTF-8 字节，再用 `Metadata.from_email()` 读回，检查 `summary` 和 `description` 是否与原文一致。

在项目根目录运行以下命令。

```bash
python3 -I -B -S examples_local/ex07_unicode.py
```

**实际输出**

```text
摘要： 多语言文本示例
正文： 你好，世界！Café ☕
UTF-8 往返后摘要和正文一致： True
发行包名 'Text_Demo' -> text-demo
发行包名 '中文_Demo' -> InvalidName
```

摘要和正文中的中文、重音字母 `é` 和符号 `☕` 都完整保留。发行包名有单独的字符规则，只允许 ASCII 字母、数字、点、下划线和连字符，首尾必须是字母或数字。`canonicalize_name()` 默认只做规范化。传入 `validate=True` 后，它会先校验名称，因此 `中文_Demo` 会触发 `InvalidName`。

## 常见坑

| 示例 | 容易出错的地方 | 如何处理 |
| --- | --- | --- |
| 01 | 用字符串比较版本会得到 `"1.10" < "1.9"` | 用 `Version("1.10") > Version("1.9")`。排序版本字符串时可用 `sorted(versions, key=Version)`。 |
| 02 | 逐个用 `in` 检查预发布版，结果可能与批量筛选不同 | 在本例的默认策略下，`"1.5rc1" in spec` 为真，但 `list(spec.filter(["1.4", "1.5rc1"]))` 只返回 `["1.4"]`。需要根据整批候选决定是否保留预发布版时，用 `filter()`。 |
| 03、07 | 把规范化成功当作输入合法的依据 | 校验包名时传入 `validate=True`。校验版本时用 `Version()` 并捕获 `InvalidVersion`，因为 `canonicalize_version("1..2")` 会原样返回 `"1..2"`。 |
| 04 | 用运行脚本的机器判断另一台机器能安装哪些 wheel | `sys_tags()` 描述当前环境。跨平台筛选时，像示例 04 一样显式指定目标 Python 版本、ABI 和平台。 |
| 05 | 给 `evaluate_prepared()` 的字典缺少标记引用的字段 | 示例只用到 `python_version` 和 `sys_platform`。若新增引用 `python_full_version` 的条件，也要传入目标环境的完整版本号，否则会触发 `UndefinedEnvironmentName`。 |
| 06 | 以为 `validate_order=True` 会自动排序 | 该参数检查输入顺序，遇到 `py3.py2` 会引发 `UnsortedTagsError`。默认输出中的顺序来自脚本显式调用的 `sorted()`。 |

## 公开 API 清单

本地[源码版本](src/packaging/__init__.py)为 `26.5.dev0`。下面按 13 个公开子模块的 `__all__` 列出导出名称，并补充常用方法和属性。各入口从对应子模块导入，例如 `from packaging.specifiers import SpecifierSet`。

### 版本与依赖

#### [`packaging.version`](src/packaging/version.py) · 版本号（PEP 440）

- `Version` 和 `parse()` 将字符串解析为可排序的不可变版本对象。`Version.from_parts()` 可从各段构造版本。
- `epoch`、`release`、`pre`、`post`、`dev`、`local` 表示版本的各个部分。`is_prerelease` 可识别预发布版和开发版。
- `normalize_pre()` 统一预发布标记，如把 `alpha` 转成 `a`。`VERSION_PATTERN` 是可嵌入其他正则表达式的模式。无效版本会引发 `InvalidVersion`。

#### [`packaging.specifiers`](src/packaging/specifiers.py) · 版本约束（PEP 440）

- `Specifier` 表示单条约束，如 `>=1.2`。`SpecifierSet` 要求逗号分隔的条件同时成立，支持用 `&` 合并约束。二者的抽象基类是 `BaseSpecifier`，语法错误对应 `InvalidSpecifier`。
- `contains()` 或 `in` 检查单个版本，`filter()` 筛选一批候选项。`prereleases` 控制预发布版的处理方式。
- `SpecifierSet.is_unsatisfiable()` 检查条件是否互相矛盾，如 `>=2,<1`。`to_range()` 将约束转换成版本范围。

#### [`packaging.ranges`](src/packaging/ranges.py) · 版本范围

- `VersionRange` 可由 `SpecifierSet.to_range()` 或类方法 `empty()`、`full()`、`singleton()`、`from_bounds()` 创建。支持交集、并集、差集和补集。
- `relation()` 返回 `RangeRelation`，用于判断子集、相交或互斥等关系。`to_specifier_set()` 尝试还原约束，无法表示时返回 `None`。

#### [`packaging.requirements`](src/packaging/requirements.py) · 依赖声明（PEP 508）

- `Requirement` 提供 `name`、`extras`、`specifier`、`url`、`marker` 五个字段。直接引用的地址保存在 `url`，没有环境条件时 `marker` 为 `None`。语法错误对应 `InvalidRequirement`。

#### [`packaging.markers`](src/packaging/markers.py) · 环境条件

- `Marker.evaluate()` 在当前环境或传入的覆盖值下判断条件。`default_environment()` 返回 `Environment` 字典。`EvaluateContext` 的取值为 `metadata`、`lock_file`、`requirement`。
- 批量判断时，可用 `prepare_environment()` 准备一次环境，再调用 `evaluate_prepared()`。相关异常有 `InvalidMarker`、`UndefinedComparison`、`UndefinedEnvironmentName`。

#### [`packaging.dependency_groups`](src/packaging/dependency_groups.py) · 依赖组（PEP 735）

- `DependencyGroupResolver` 接收 `pyproject.toml` 的 `[dependency-groups]` 映射。`lookup()` 保留组引用 `DependencyGroupInclude`，`resolve()` 展开引用并返回 `Requirement` 元组。`resolve_dependency_groups()` 直接返回依赖字符串元组。
- 重名、循环引用和非法对象分别对应 `DuplicateGroupNames`、`CyclicDependencyGroup`、`InvalidDependencyGroupObject`。

### 分发文件与兼容性

#### [`packaging.utils`](src/packaging/utils.py) · 名称、版本与文件名

- `canonicalize_name()` 将 `My_Pkg` 规范化为 `my-pkg`，返回类型为 `NormalizedName`。`is_normalized_name()` 检查名称是否规范。`canonicalize_version()` 默认去掉发布段末尾多余的零。
- `parse_sdist_filename()` 从源码包文件名提取规范化名称和版本。`parse_wheel_filename()` 还返回构建标记 `BuildTag` 和兼容标签集合。
- 相关异常有 `InvalidName`、`InvalidSdistFilename`、`InvalidWheelFilename`。

#### [`packaging.tags`](src/packaging/tags.py) · wheel 兼容标签（PEP 425）

- `Tag` 表示解释器、ABI 和平台三元组，如 `py3-none-any`。`parse_tag()` 解析并展开压缩标签。`sys_tags()` 按优先级列出当前环境支持的标签。`create_compatible_tags_selector()` 据此筛选并排序候选项。
- `cpython_tags()`、`generic_tags()`、`compatible_tags()`、`pure_python_tags()` 生成不同类别的兼容标签。
- `platform_tags()` 生成当前平台的标签。特定平台入口有 `mac_platforms()`、`ios_platforms()`、`tvos_platforms()`、`watchos_platforms()`、`visionos_platforms()`、`android_platforms()`。
- `interpreter_name()`、`interpreter_version()`、`interpreter_abi()` 提供解释器信息。另有缩写表 `INTERPRETER_SHORT_NAMES` 和类型别名 `PythonVersion`、`AppleVersion`。
- 相关异常有 `InvalidTag`、`UnsortedTagsError`、`TooManyTagsError`。

### 元数据、来源和锁文件

#### [`packaging.metadata`](src/packaging/metadata.py) · 发行包核心元数据

- `parse_email()` 解析 `METADATA` 或 `PKG-INFO` 的内容，分别返回 `RawMetadata` 字典和未解析的字段。
- `Metadata.from_email()` 和 `Metadata.from_raw()` 默认校验字段，并将版本、Python 版本约束和依赖声明转成 `Version`、`SpecifierSet` 和 `Requirement` 对象。字段错误以 `InvalidMetadata` 表示，校验时通过 `ExceptionGroup` 汇总。
- `as_rfc822()` 返回使用 `RFC822Policy` 的 `RFC822Message`，可输出为文本或字节。

#### [`packaging.licenses`](src/packaging/licenses/__init__.py) · 许可证表达式

- `canonicalize_license_expression()` 校验 SPDX 表达式并返回 `NormalizedLicenseExpression`，例如将 `mit or apache-2.0` 规范化为 `MIT OR Apache-2.0`。无效表达式会引发 `InvalidLicenseExpression`。

#### [`packaging.direct_url`](src/packaging/direct_url.py) · 直接安装来源（PEP 610）

- `DirectUrl` 用 `from_dict()`、`to_dict()` 和 `validate()` 转换并校验 `direct_url.json` 数据。`ArchiveInfo`、`DirInfo`、`VcsInfo` 分别描述归档文件、本地目录和版本控制仓库，三者须选其一。校验错误对应 `DirectUrlValidationError`。

#### [`packaging.pylock`](src/packaging/pylock.py) · 锁文件（PEP 751）

- `is_valid_pylock_path()` 检查文件名。`Pylock.from_dict()` 接收已解析的 TOML 映射，`to_dict()` 转回映射，`validate()` 校验内容。
- `Pylock.select()` 根据环境、可选功能、依赖组和兼容标签选出 `Package` 及其安装来源。来源类型包括 `PackageWheel`、`PackageSdist`、`PackageArchive`、`PackageDirectory`、`PackageVcs`。
- 相关异常有 `PylockValidationError`、`PylockUnsupportedVersionError`、`PylockSelectError`。

#### [`packaging.errors`](src/packaging/errors.py) · 错误汇总

- `ExceptionGroup` 汇总元数据或依赖组校验中的多个错误，可通过 `exceptions` 逐项查看。`packaging.metadata` 也导出这个名称。

## 内部实现

沿用示例 01 的 `demo[fast]>=1.2,<2; python_version >= "3.10"`。解析后，调用方先用 `req.marker` 判断目标环境是否需要这个依赖，再用 `req.specifier` 筛选包版本。下面的私有名称和源码行号对应本地 `26.5.dev0`。

### 从依赖文本到环境判断

1. **按需分词。** [`Tokenizer`](src/packaging/_tokenizer.py#L98) 保存原文、当前位置和一个待取的词元。解析器按语法指定要匹配的正则规则。`peek()` 只查看，`read()` 取走已匹配的词元并推进位置。位置信息也用于生成示例 03 中的错误指示符 `^`。
2. **递归下降解析。** [`_parse_requirement()`](src/packaging/_parser.py#L116) 依次读取包名、可选功能、版本约束或直接引用，最后处理可选的环境标记。它返回具名元组 `ParsedRequirement`。[`Requirement.__init__()`](src/packaging/requirements.py#L137) 把可选功能列表转成集合 `{"fast"}`，复用已解析的约束集和标记结构。
3. **求值。** [标记解析器](src/packaging/_parser.py#L372) 把单次比较存为三元组，如 `(Variable("python_version"), Op(">="), Value("3.10"))`。逻辑运算符连接这些三元组，括号形成嵌套列表。[`_evaluate_markers()`](src/packaging/markers.py#L368) 递归计算子列表，遇到 `or` 就另起一组，组内用 `all()`，组间用 `any()`。因此 `A or B and C` 按 `A or (B and C)` 求值。

对 `python_version` 这类版本字段，[`_eval_op()`](src/packaging/markers.py#L307) 会尝试用运算符和右值构造 `Specifier`，再检查左值。因此 Python 3.9 不满足 `>=3.10`。示例 05 中的 `evaluate_prepared()` 直接读取传入的字典，缺少用到的字段会引发 `UndefinedEnvironmentName`。

### Version 如何比较版本

[`Version.__init__()`](src/packaging/version.py#L424) 对只含数字和点的输入直接分段并转成整数元组。其他输入通过预编译正则完整匹配，分别保存 `epoch`、发布段、预发布段、后发布段、开发段和本地版本段。

比较时，[`_cmpkey()`](src/packaging/version.py#L1195) 把这些字段编码为可按字典序比较的元组 `(epoch, release, suffix)`，有本地版本时再追加一项。比较键和哈希值都按需计算并缓存。

| 比较键中的部分 | 编码规则 | 对排序的影响 |
| --- | --- | --- |
| `epoch`、`release` | 先比较纪元，再比较去掉末尾零的整数元组。原始 `.release` 保留末尾零 | `1.0 == 1.0.0`，`1.9 < 1.10` |
| `suffix` | 六个整数依次记录预发布、后发布和开发段各自的排序等级与序号 | `1.dev1 < 1a1 < 1b1 < 1rc1 < 1 < 1.post1` |
| 本地版本 | 文本段编码为 `(-1, 文本)`，数字段编码为 `(数字, "")`，避开字符串与整数直接比较 | `1 < 1+abc < 1+2 < 1+10` |

### SpecifierSet 如何匹配候选版本

`Specifier` 用二元组保存运算符和版本文本，如 `(">=", "1.2")`。`SpecifierSet` 把多条规则存入元组 `_specs`。转成字符串、判等或计算哈希时，[`_canonical_specs()`](src/packaging/specifiers.py#L952) 才按字符串排序、去重并缓存结果。这解释了示例 01 中 `>=1.2,<2` 的显示顺序。

**检查单个版本。** [`contains()`](src/packaging/specifiers.py#L1352) 在尚未缓存区间时，会对普通约束逐条尝试 [`_fast_match()`](src/packaging/specifiers.py#L86)。它直接比较版本键，任一条件失败就返回 `False`。遇到 `~=`、通配符或带本地段的候选版本等情况，就计算并缓存约束的交集。`===` 单独按忽略大小写的原始文本匹配。

**构造区间。** [`_ranges.py`](src/packaging/_ranges.py#L658) 用 `(LowerBound, UpperBound)` 表示一个区间，端点记录边界值和是否包含该值。PEP 440 对某些运算符规定了特殊边界。

| 约束 | 内部边界 | 结果 |
| --- | --- | --- |
| `>=1.2,<2` | 交集为 `[1.2, 2.dev0)` | `2.0rc1` 排在 `2.dev0` 和 `2.0` 之间，即使设置 `prereleases=True` 也超出上界 |
| `==1.2.*` | 从 `1.2.dev0` 到 `1.3.dev0`，左闭右开 | 匹配 `1.2.5`，排除 `1.20` |
| `==1.4` | 用 [`BoundaryVersion`](src/packaging/_ranges.py#L72) 表示排在所有 `1.4+本地段` 之后的虚拟上界 | 匹配 `1.4+build.1`，排除 `1.4.post1` |

**合并与查询。** `!=` 可以把范围切成多段。[`intersect_ranges()`](src/packaging/_ranges.py#L487) 用两个指针扫描两组各自有序、互不重叠的区间，取较大的下界和较小的上界，保留非空交集，推进先结束的一侧。两组分别有 `m`、`n` 段时，一次求交只需 `O(m+n)` 次边界比较。[`VersionRange` 求并集](src/packaging/ranges.py#L132) 时先按下界归并。如果相邻两段重叠，或两段之间容不下任何合法版本，就把它们合成一段。

单区间可直接检查上下界。多区间由 [`IntervalIndex`](src/packaging/_ranges.py#L344) 管理，按查询次数和区间数量估算何时值得缓存全部端点。建表后用 `bisect_right` 二分查找。每越过一个起点就进入区间，越过一个终点就离开，所以插入位置为奇数时命中。

### 为什么批量筛选有时会返回预发布版

示例 02 的 `>=1.2,<2` 没有明确要求预发布版。默认策略下，[`filter_by_ranges()`](src/packaging/_ranges.py#L534) 暂存先遇到的合格预发布版，遇到合格正式版就直接产出。只有遍历结束仍未找到合格正式版时，才产出缓存中的预发布版。传入 `key` 时，用提取的版本做判断，产出的仍是原记录。

- 第一组记录的版本依次为 `1.4`、`1.5rc1`、`2.0`。先找到正式版 `1.4`，随后跳过预发布版 `1.5rc1`，再排除超出上界的 `2.0`。最终只返回 `1.4` 对应的 wheel 记录。
- 第二组记录的版本依次为 `1.5rc1`、`2.0`。先暂存 `1.5rc1`，再排除 `2.0`。遍历结束时仍未找到合格正式版，于是返回 `1.5rc1` 对应的 sdist 记录。

### wheel 如何按兼容性排序

[`parse_wheel_filename()`](src/packaging/utils.py#L202) 拆出名称、版本、构建标记和标签文本。[`parse_tag()`](src/packaging/tags.py#L251) 把解释器、ABI、平台各自的选项做笛卡尔积，生成 `frozenset[Tag]`。它在展开前先将三组的长度相乘并检查 `limit`，所以示例 06 在上限为 1 时就能拒绝含两个标签的输入。

[`create_compatible_tags_selector()`](src/packaging/tags.py#L1185) 将目标环境支持的标签按顺序编号，存入 `Tag → 首次出现的位置` 字典。每个文件取所有匹配标签中的最小编号，无匹配的文件被跳过。候选按编号稳定排序，同分时保留输入顺序。示例 04 中，脚本负责按版本从高到低尝试，选择器负责在同一版本内给兼容文件排序。

### 其他模块如何复用这些结构

| 模块 | 关键数据结构与算法 |
| --- | --- |
| [元数据](src/packaging/metadata.py#L566) | `parse_email()` 分开保存已识别和未解析的字段。`_Validator` 描述符把原始字段转换成 `Version`、`Requirement` 等对象，并写入实例的 `__dict__`。默认校验会主动读取字段，通过 [`_ErrorCollector`](src/packaging/errors.py#L40) 汇总错误。设为 `validate=False` 时，转换推迟到首次访问。 |
| [依赖组](src/packaging/dependency_groups.py#L178) | `_validate()` 沿组引用做深度优先遍历。当前路径栈用于识别循环，`visited` 集合用于跳过已检查的共享子组。`_resolve()` 按声明顺序展开引用，将每组的 `Requirement` 元组缓存起来。 |
| [许可证](src/packaging/licenses/__init__.py#L76) | 用括号深度和“下一项是否应为操作数”检查表达式结构，再查本地 SPDX 字典校验标准许可证与例外标识符，恢复规范大小写。 |
| [直接安装来源](src/packaging/direct_url.py#L236) | `DirectUrl._from_dict()` 将嵌套映射转换为数据类，统计归档、目录和版本控制三种来源中有几项存在，要求恰好一项。 |
| [锁文件](src/packaging/pylock.py#L649) | `Pylock.select()` 先按环境标记和 Python 版本要求筛选，用包名字典检测重复入选。对提供发行文件的包，默认复用标签选择器挑选 wheel，找不到兼容项时尝试源码包。 |

## 总结与适用场景

处理一条依赖时，可以把判断拆成三个问题。**目标环境需要它吗？** 用 `Requirement` 解析声明，通过 `Marker` 判断条件。**哪些版本满足要求？** 用 `SpecifierSet` 筛选，再用 `Version` 比较版本。**哪个文件适合目标环境？** 解析 wheel 文件名，按目标解释器、ABI 和平台支持的标签选择文件。

示例 04 中，`data-kit` 的 `1.11` 满足 `>=1.8,<2`，但缓存里这个版本只有 CPython 3.12 的 wheel。目标是 CPython 3.11，所以脚本继续检查 `1.10`，最终选中 Windows x86-64 构建。这个例子说明，选择“有兼容文件的最高版本”需要同时检查版本和文件。

| 适用场景 | 可以得到的结果 | 参考示例 |
| --- | --- | --- |
| 升级前评估候选版本 | 从已有发行记录中筛出满足约束的版本，按项目策略处理预发布版 | [01 基本用法](examples_local/ex01_basic.py)、[02 批量筛选](examples_local/ex02_more.py) |
| 提交前检查依赖声明 | 定位缺失的分隔符，区分语法错误和合法但互相矛盾的版本约束 | [03 边界与异常](examples_local/ex03_edge.py) |
| 准备离线部署 | 按目标平台挑选 wheel，列出缓存中缺少兼容文件的包，检查压缩标签顺序和展开数量 | [04 缓存检查](examples_local/ex04_real.py)、[06 可选参数](examples_local/ex06_options.py) |
| 规划跨平台测试 | 从 `pyproject.toml` 生成按 Python 版本和平台划分的直接依赖清单 | [05 CSV 报告](examples_local/ex05_compose.py) |
| 发布前检查元数据 | 校验发行包名，确认中文摘要和多语言正文在 UTF-8 读写后保持一致 | [07 Unicode](examples_local/ex07_unicode.py) |

**使用边界。** 以上判断依赖调用方提供的声明、候选版本和文件信息。直接依赖清单没有展开传递依赖，wheel 标签匹配也无法保证程序运行正常。完整的依赖求解和安装交给上层工具，运行结果还需在目标环境中测试。

## 本地测试与示例运行汇总

使用 Python 3.12.3 离线运行。已逐个核对测试和示例加载的 `packaging` 模块，均来自当前项目的 `src/packaging/`，版本为 `26.5.dev0`。

| 检查范围 | 结果 |
| --- | --- |
| [`test_local.py`](test_local.py) | 7 个测试类，53 个测试全部通过，0 失败、0 错误、0 跳过 |
| [`examples_local/`](examples_local/) 的示例 01 至 07 | 7 个脚本均以退出码 0 结束，标准错误输出均为空 |
| 示例输出与笔记对照 | 共 48 行标准输出，逐行与上文对应的“实际输出”一致 |

最终复跑时，`unittest` 按测试方法计数，`subTest()` 的多组输入计入所属方法。53 个测试均来自 `test_local.py`。离线环境缺少 `pytest`、`hypothesis`、`pretend` 和 `tomli_w`，因此未运行 `tests/` 下的上游测试套件。

示例 03、06、07 捕获并打印了预期异常。示例 04 报告 `image-core` 缺少兼容的 wheel，符合模拟缓存的内容。本次没有需要修复的失败项。

在项目根目录可用以下命令复跑测试和示例。

```bash
python3 -I -B -S test_local.py -v
for script in examples_local/ex*.py
do
    python3 -I -B -S "$script"
done
```
