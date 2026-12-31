# importlib-metadata 阅读笔记

## 解决什么问题

程序想知道当前环境里某个库的版本、依赖、安装文件，或有哪些插件可用时，可以直接查询安装时写入的**发行包元数据**，无需先导入目标模块。发行包 `importlib-metadata` 的导入名是 `importlib_metadata`。它提供标准库 `importlib.metadata` 的功能，也将较新 Python 版本的改进带到较早版本。

按名称查询时传入**发行包名**，例如 `version("importlib-metadata")`。如果只知道代码中的顶层导入名，可以用 `packages_distributions().get("importlib_metadata", [])` 反查。一个命名空间包可能由多个发行包共同提供，所以结果是列表。

默认查找器沿 `sys.path` 搜索目录和 ZIP 文件中的 `.dist-info`、`.egg-info` 等元数据，读取 `METADATA` 或 `PKG-INFO`。按 README 的说明，主要支持由 PyPA 工具或其他兼容工具安装的第三方发行包。标准库模块和未安装元数据的包不在支持范围内。

## 公开 API

以下按 [`importlib_metadata/__init__.py`](importlib_metadata/__init__.py) 的 `__all__` 整理，共 17 项。

### 8 个查询函数

| 函数 | 用途与返回值 |
| --- | --- |
| `version(distribution_name)` | 读取 `Version` 字段，返回版本字符串。 |
| `metadata(distribution_name)` | 返回 `PackageMetadata`，可按字段名取值，用 `get_all()` 读取重复字段，或用 `.json` 取得可转为 JSON 的字典。 |
| `distribution(distribution_name)` | 查找单个发行包，返回符合 `IDistribution` 协议的对象。需要同时读取版本、依赖和入口点时可复用此对象。 |
| `distributions(**kwargs)` | 返回可迭代的发行包对象集合。默认枚举当前环境，可用 `name` 或 `path` 缩小搜索范围。 |
| `files(distribution_name)` | 根据 `RECORD` 等清单列出实际存在的文件，返回路径对象列表。缺少文件清单时返回 `None`。 |
| `requires(distribution_name)` | 从 `Requires-Dist` 或旧式 `requires.txt` 读取声明的依赖，返回字符串列表，可能包含版本约束和环境标记。缺少依赖记录时返回 `None`。 |
| `entry_points(**params)` | 汇总已安装发行包声明的入口点，返回 `EntryPoints`。可按 `group`、`name` 等属性筛选。 |
| `packages_distributions()` | 返回从顶层导入名到发行包名列表的映射。优先读取 `top_level.txt`，缺少声明时从文件列表推断。 |

### 7 个类与协议

| 名称 | 作用 |
| --- | --- |
| `Distribution` | 发行包抽象基类。用 `from_name()` 按名查找、`discover()` 枚举，或用 `at()` 从指定元数据路径构造对象。 |
| `IDistribution` | 发行包对象协议，定义 `.name`、`.version`、`.metadata`、`.files`、`.requires`、`.entry_points`、`.origin` 等属性。 |
| `DistributionFinder` | 自定义查找器的扩展接口。实现 `find_distributions(context)`，按 `Context` 提供的名称、路径等条件查找发行包。 |
| `PackageMetadata` | 定义元数据字段查询和转换操作的协议。 |
| `PackagePath` | 发行包中的文件路径，可用 `locate()` 定位，或用 `read_text()`、`read_binary()` 读取内容。 |
| `IPackagePath` | 文件路径对象协议，包含所属发行包 `.dist`、可选的哈希 `.hash` 和大小 `.size` 等信息。 |
| `SimplePath` | 底层路径协议，定义路径拼接、读取和存在性检查等操作。 |

### 2 个异常

- `PackageNotFoundError` 表示按名称查找时没有找到匹配的发行包。
- `MetadataNotFound` 表示已定位发行包，但读取核心元数据时找不到元数据文件。若文件存在、仅缺少所查询的字段，用方括号取值会触发 `KeyError`。

### 如何读入口点

`EntryPoints` 和 `EntryPoint` 是查询结果中常见的类型，均未列入上述 `__all__`。例如，`entry_points(group="console_scripts")` 列出命令行入口点。返回的集合支持 `.select(name="…")` 继续筛选，也可用 `.names` 和 `.groups` 查看名称和分组。

单个入口点的 `.name` 是注册名，`.group` 是分组，`.value` 指向目标（如 `demo.cli:main`）。查看声明无需加载插件。调用 `.load()` 才会导入目标模块并返回对应的模块或对象。若只关心某个发行包，可用 `distribution(name).entry_points.select(group="console_scripts")`。

## 第 2 步：查询已安装的 pip

[`ex01_basic.py`](examples_local/ex01_basic.py) 从当前仓库导入 `importlib_metadata`，用 `version("pip")` 查询版本，再用 `distribution("pip")` 取得发行包对象，读取 `.name` 和 `.metadata["Summary"]`。

在项目根目录运行 `python3 -B examples_local/ex01_basic.py`，本次实际输出如下。

```text
版本 24.0
发行包名 pip
简介 The PyPA recommended tool for installing Python packages.
```

这里的 `24.0` 是本机安装的 pip 版本。当前 Python 3.12.3 环境缺少 `lazy-importer` 和 `zipp`，示例仅在本进程中用 `contextlib.nullcontext` 让导入立即执行，并用标准库 `zipfile` 提供 ZIP 支持。元数据查询由仓库源码完成。

## 第 3 步：按分组和名称筛选入口点

[`ex02_more.py`](examples_local/ex02_more.py) 复用上一步的本地导入设置，调用 `entry_points(group="console_scripts", name="pip")`。两个条件须同时满足，因此同组的 `pip3` 和 `pip3.12` 都不会匹配。

在项目根目录运行 `python3 -B examples_local/ex02_more.py`，本次实际输出如下。

```text
匹配数量 1
[console_scripts] pip -> pip._internal.cli.main:main
```

冒号左侧是模块名，右侧是模块中的函数名。示例只读取入口点声明，没有调用 `.load()`，也没有执行 pip 命令。

## 第 4 步：发行包名称的边界情况

[`ex03_edge.py`](examples_local/ex03_edge.py) 用四种输入调用 `version()`，逐次捕获预期异常，让后续查询继续执行。在项目根目录运行 `python3 -B examples_local/ex03_edge.py`，本次实际输出如下。

```text
'' -> ValueError: A distribution name is required.
'ex03-missing-distribution' -> PackageNotFoundError: No package metadata was found for ex03-missing-distribution
'typing-extensions' -> 4.10.0
'Typing._-Extensions' -> 4.10.0
```

- 空字符串在查找前就触发 `ValueError`。
- `ex03-missing-distribution` 在当前环境中没有匹配的发行包，触发 `PackageNotFoundError`。
- 默认查找器将名称转为小写，并把连续的 `.`、`_`、`-` 归并为一个下划线。最后两种写法都得到 `typing_extensions`，因此查到同一发行包。

## 第 5 步：离线检查项目运行环境

在新环境中启动项目前，可以先用 [`ex04_real.py`](examples_local/ex04_real.py) 检查 Python 版本和直接运行依赖。脚本用 `tomllib` 读取本仓库的 `pyproject.toml`，用 `packaging` 解析版本约束和环境标记，再用 `importlib_metadata.version()` 查询每个适用依赖的已安装版本。

在项目根目录运行 `python3 -B examples_local/ex04_real.py`，本次实际输出如下。

```text
Python 3.12.3 满足 >=3.11
[缺失] zipp>=3.20
[缺失] lazy-importer>=0.1
```

当前 Python 版本低于 3.15，因此 `lazy-importer` 的环境条件成立，两项依赖都需要安装。第 2 步的临时兼容处理只让示例能导入本库，不会生成发行包元数据。检查仍能发现两项缺失，脚本不会安装任何包。

## 第 9 步：用标准库生成 wheel 清单

[`ex05_compose.py`](examples_local/ex05_compose.py) 用 `pathlib` 按文件名顺序遍历 `tests/data/` 下的示例 wheel。对每个文件，`importlib_metadata.distributions(path=[str(wheel)])` 只在该归档内查找发行包，读取名称和版本。随后用 `zipfile` 统计文件数和未压缩总字节数，用 `csv.writer` 将结果写到标准输出。整个过程无需安装示例包或解压到磁盘。

在项目根目录运行 `python3 -B examples_local/ex05_compose.py`，本次实际输出如下。

```csv
wheel,name,version,files,uncompressed_bytes
example-21.12-py3-none-any.whl,example,21.12,6,850
example2-1.0.0-py3-none-any.whl,example2,1.0.0,5,590
```

`files` 和 `uncompressed_bytes` 包括 `.dist-info` 中的元数据文件，排除目录条目。

## 第 10 步：限定搜索范围，按目标函数查找命令

[`ex06_options.py`](examples_local/ex06_options.py) 演示两组较少用的参数。

- `distributions(context=...)` 接收 `DistributionFinder.Context`。把两个本地 wheel 的路径放入 `path`，省略 `name` 时会列出其中的全部发行包，指定 `name='EXAMPLE'` 时只匹配 `example`。传入 `context` 后，再向同一次调用单独传入 `name` 或 `path` 会触发 `ValueError`。
- `dist.entry_points.select(group='console_scripts', module='example', attr='main')` 按目标模块和属性查找命令。无需调用 `.load()`，就能看到哪些命令指向 `example:main`。

在项目根目录运行 `python3 -B examples_local/ex06_options.py`，本次实际输出如下。

```text
全部发行包 ['example', 'example2']
name='EXAMPLE' -> example 21.12
example:main -> ['Example', 'example']
```

发行包查找会忽略名称的大小写，入口点则保留了 `Example` 和 `example` 两个不同的注册名。

## 内部实现

### 从一次版本查询看发行包发现

以 [`test_local.py`](test_local.py) 中的临时发行包为例，`version("demo-tools")` 最终读到 `demo_tools-1.2.3.dist-info/METADATA` 中的 `Version: 1.2.3`。目录名用于定位候选，返回的版本字符串取自文件内容。

1. [`version()`](importlib_metadata/__init__.py#L1199) 调用 `distribution()`，后者交给 `Distribution.from_name()` 按名称查找。空名称在搜索前就会触发 `ValueError`。
2. [`Distribution.discover()`](importlib_metadata/__init__.py#L539) 将名称和路径放入 `DistributionFinder.Context`，也可直接接收第 10 步构造的上下文。它从 `sys.meta_path` 中找出提供 `find_distributions()` 的查找器，用 `itertools.chain.from_iterable` 按顺序逐个取出结果。
3. [`MetadataPathFinder`](importlib_metadata/__init__.py#L1054) 沿 `context.path` 搜索，默认使用 `sys.path`，把每个命中的元数据路径包装成 `PathDistribution`。因此 `sys.meta_path` 决定由哪些查找器处理请求，`sys.path` 则提供默认搜索位置。
4. [`_prefer_valid()`](importlib_metadata/__init__.py#L559) 用 [`bucket`](importlib_metadata/_itertools.py) 按是否有元数据分组。遍历中遇到缺少元数据的候选，先用 `deque` 暂存。`from_name()` 取第一个有元数据的候选即可停止。如果全部缺失，就回退到第一个候选。完全没有候选时才抛出 `PackageNotFoundError`。

同名的两个版本都有元数据时，搜索顺序靠前的版本胜出，算法没有比较版本号。`PathDistribution._has_metadata()` 只检查文件是否存在，所以找到发行包后，读取 `.version` 仍可能因缺少 `Version` 字段而抛出 `KeyError`。

### 目录和 wheel 如何共用索引

| 结构 | 保存的内容与查找方式 |
| --- | --- |
| [`Prepared`](importlib_metadata/__init__.py#L1005) | 每次查询预先计算两种名称。普通索引把 `Demo._-Tools` 归一化为 `demo_tools`。旧式 egg 索引只转小写并替换连字符，得到 `demo.__tools`。 |
| [`FastPath`](importlib_metadata/__init__.py#L899) | 表示一个搜索位置。先用 `os.listdir()` 列出目录，失败后尝试按 ZIP 读取。ZIP 中的成员名按第一个斜杠切分，用 `dict.fromkeys()` 保序去重，得到顶层条目。 |
| [`Lookup`](importlib_metadata/__init__.py#L954) | 用两个 [`FreezableDefaultDict(list)`](importlib_metadata/_collections.py) 保存“归一化名称 → 路径列表”。`infos` 收录 `.dist-info` 和 `.egg-info`，`eggs` 收录旧式 `.egg` 下的 `EGG-INFO`。建表后调用 `freeze()`，查询缺失键会返回空列表且不插入新键。 |

第一次搜索某个位置时需要扫描条目。之后，`FastPath.__new__` 用 LRU 缓存复用同一路径的对象，实例的 [`method_cache`](importlib_metadata/_functools.py) 再以该位置的修改时间为键缓存 `Lookup`。修改时间未变且缓存命中时，按名称查询只需在该位置查两张字典。枚举全部发行包时仍需遍历各个路径列表。

缓存保存的是路径索引。`Distribution.metadata` 是普通属性，每次访问都会重新读取并解析文本。需要读取多个字段时，可以先保存 `meta = dist.metadata`，再从 `meta` 取值。

### 从元数据文件构造 Python 对象

[`Distribution`](importlib_metadata/__init__.py#L466) 把读取和定位交给 `read_text()`、`locate_file()` 两个抽象方法。默认实现 `PathDistribution` 从元数据目录读取说明文件，从该目录的父路径定位发行包文件。上层解析逻辑因此可以同时处理普通目录和 wheel。

| 查询 | 解析算法与结果 |
| --- | --- |
| `metadata()` | 依次尝试 `METADATA`、`PKG-INFO` 和旧式单文件 `.egg-info`。用 `email.message_from_string()` 解析后，由 [`Message`](importlib_metadata/_adapters.py) 修复多行缩进，把正文放入 `Description`。重复字段可用 `get_all()` 读取，缺少核心元数据文件时抛出 `MetadataNotFound`。 |
| `requires()` | 优先读取所有 `Requires-Dist` 字段。回退到旧式 `requires.txt` 时，把分节中的可选依赖和环境条件合并到每条依赖字符串中。例如 `[test]` 下的 `helper` 会变成 `helper; extra == "test"`。 |
| `files()` | 依次尝试 `RECORD`、`installed-files.txt`、`SOURCES.txt`。用 `csv.reader` 拆分记录，构造带所属发行包、哈希和大小的 `PackagePath`，再用 `locate().exists()` 过滤失效路径。没有清单时返回 `None`，清单中所有文件均已丢失时返回 `[]`。 |
| `packages_distributions()` | 遍历发行包，优先采用 `top_level.txt`。缺少声明时从文件路径推断顶层名，例如 `demo_lib.py` 和 `demo_lib/__init__.py` 都得到 `demo_lib`。用集合对单个发行包内推断出的名称去重，再用 `defaultdict(list)` 汇总一个导入名对应的多个发行包。 |

### 入口点的去重、筛选与加载

全局 [`entry_points()`](importlib_metadata/__init__.py#L1237) 先把有元数据的发行包排在前面，再用 `unique_everseen()` 的 `seen` 集合按归一化发行包名保留首次出现的对象。**去重的单位是发行包**，同一发行包中指向同一函数的多个命令仍会保留。

以第 10 步的 `example = example:main` 为例，[`Sectioned`](importlib_metadata/__init__.py#L122) 逐行跟踪当前分组 `[console_scripts]`，跳过空行和注释。`Pair.parse()` 在第一个等号处分割名称和值，随后生成 `EntryPoint`，并关联所属发行包。

- **筛选入口点时**，[`EntryPoints`](importlib_metadata/__init__.py#L365) 这个 `tuple` 子类的 `.select()` 方法逐项调用 `matches()`，只有全部条件都相等时才保留该项。全局查询会先汇总入口点再筛选，已知目标发行包时可直接用 `dist.entry_points.select(...)`。
- **解析目标时**，首次访问 `.module`、`.attr` 或 `.extras` 会触发 `_match` 用正则表达式解析目标字符串，并通过 `cached_property` 保存成功的匹配结果。因此格式错误的引用可以先读出原始 `.value`，访问 `.module` 时才报 `ValueError`。
- **加载目标时**，[`load()`](importlib_metadata/__init__.py#L266) 调用 `import_module()` 导入目标模块，再沿点分隔的属性名逐层执行 `getattr()`。对于 `example:main`，它返回 `main` 函数对象，调用函数仍由使用者决定。
