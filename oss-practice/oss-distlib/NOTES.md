# distlib 阅读笔记

## 这个库解决什么问题

`distlib` 是面向第三方打包、安装和分发工具的低层 Python 库。它把分发格式、元数据、依赖关系、版本约束、文件清单、资源读取和脚本安装等常见工作，按 Python 打包规范提供可复用的实现，减少各工具各自实现一套规则而产生的不一致。

README 中列出的主要能力包括

- 依据 PEP 376 查询已安装分发、读取 `dist-info`/`egg-info`，并建立依赖图
- 访问和操作 PyPI 兼容的软件包索引，包含上传、下载、签名和验证相关接口
- 读写 PEP 241、314、345、566、643 等版本的分发元数据
- 解析和解释 PEP 508 环境标记
- 为源分发维护文件清单，并支持递归 glob
- 从 PyPI、简单索引、本地目录和已安装路径定位分发
- 从文件系统或 zip 包读取 Python 包内的资源
- 生成带正确 shebang 的脚本，并在 Windows 上使用原生启动器
- 处理 PEP 440 版本，同时支持 legacy 和 semantic 版本
- 构建、安装、校验、挂载和卸载 Wheel（PEP 427）
- 提供缓存、归档、CSV、平台信息、导出入口点等打包工具函数

源码中的包版本是 `0.4.6.dev0`。`README.rst`/`setup.cfg` 声明支持 Python 2.7 以及 Python 3.6 及以上版本。这里的 API 清单以 `docs/reference.rst` 标出的接口为主，也补充了源码中明确命名且会被其他模块使用的类型和函数。没有把以下划线开头的实现细节或 `compat` 兼容层列为公共 API。

## 公共 API 清单

### `distlib`

- `__version__`
- `DistlibException`，库级异常基类

### `distlib.database`

- `DistributionPath`，扫描路径、缓存并查询已安装分发
- `Distribution`，表示一个分发及其元数据、版本、依赖和下载信息
- `BaseInstalledDistribution`、`InstalledDistribution`、`EggInfoDistribution`，分别处理安装记录、`dist-info` 和传统 `egg-info`
- `DependencyGraph`，维护分发节点、依赖边、缺失依赖和拓扑顺序
- `make_graph(dists, scheme='default')`
- `get_dependent_dists(dists, dist)`、`get_required_dists(dists, dist)`
- `make_dist(name, version, **kwargs)`，源码中供定位器构造分发对象的辅助函数

### `distlib.index`

- `PackageIndex`，对 PyPI 兼容索引执行注册、上传文件或文档、下载、搜索、签名和签名验证

### `distlib.locators`

- `Locator`，分发定位器基类，负责项目查询、URL 评分和按 requirement 定位
- `PyPIRPCLocator`、`PyPIJSONLocator`、`SimpleScrapingLocator`，分别对应 XML-RPC、JSON 和 Simple HTML 索引
- `DirectoryLocator`，从本地目录定位
- `DistPathLocator`，从 `DistributionPath` 定位
- `AggregatingLocator`，组合多个定位器
- `DependencyFinder`，为分发寻找依赖提供者
- `get_all_distribution_names(url=None)`
- `locate(requirement, prereleases=False)`，默认使用 `default_locator`
- `default_locator`，默认的 PyPI Simple 索引聚合定位器

源码还包含 `RedirectHandler`、`Page` 和 `JSONLocator` 这类索引实现辅助类型。它们可从模块访问，但参考文档没有把它们作为主要稳定接口介绍。

### `distlib.metadata`

- `Metadata`，在 JSON 格式和包元数据头之间读写、校验和转换分发元数据
- `LegacyMetadata`，处理旧式元数据头的底层实现
- `MetadataMissingError`、`MetadataConflictError`、`MetadataUnrecognizedVersionError`、`MetadataInvalidError`
- `PKG_INFO_ENCODING`、`PKG_INFO_PREFERRED_VERSION`
- `Metadata` 的常用入口包括 `read`/`read_file`、`write`/`write_file`、`todict`、`validate`、`get_requirements`、`dependencies` 和 `urls`

### `distlib.markers`

- `interpret(marker, execution_context=None)`，解释 PEP 508 环境标记并返回布尔结果

源码中还有 `Evaluator`、`default_context` 和 `interpret_parsed`，它们是解释器的组成部分。

### `distlib.manifest`

- `Manifest`，扫描目录得到文件集合，并通过 `add`、`add_many`、`process_directive` 等操作包含或排除文件

### `distlib.resources`

- `cache`，按需创建的资源文件缓存
- `finder(package)`、`register_finder(loader, finder_maker)`
- `Resource`，表示一个文件或包内资源，提供 `bytes`、`size`、`as_stream`、`path` 和 `file_path`
- `ResourceFinder`、`ZipResourceFinder`，分别从文件系统和 zip 包查找资源
- `ResourceCache`，把需要文件路径的资源提取到缓存
- `finder_for_path(path)`，按路径选择适合的资源 finder

### `distlib.scripts`

- `ScriptMaker`，根据 `module:function` 规格生成脚本，可设置目标目录、shebang、脚本变体和 Windows 启动器
- `enquote_executable(executable)`，为 shebang 中的可执行文件正确加引号

### `distlib.version`

- `Version`、`Matcher`、`VersionScheme`，版本对象、匹配器和版本方案的基类
- `NormalizedVersion`、`NormalizedMatcher`，PEP 440 版本及其匹配器
- `LegacyVersion`、`LegacyMatcher`，兼容旧式 setuptools/distribute 版本
- `SemanticVersion`、`SemanticMatcher`，语义化版本及其匹配器
- `UnsupportedVersionError`
- `is_semver(s)`、`get_scheme(name)`，判断语义版本并取得 `normalized`、`legacy`、`semantic` 或 `default` 方案

### `distlib.wheel`

- `cache`，Wheel 相关缓存
- `COMPATIBLE_TAGS`，当前 Python 可兼容的 Wheel 标签集合
- `Wheel`，解析 Wheel 文件名和元数据，并提供 `build`、`install`、`verify`、`is_compatible`、`is_mountable`、`mount`、`unmount` 和 `update`
- `is_compatible(wheel, tags=None)`

源码中的 `Mounter` 负责挂载时的导入器工作。

### `distlib.util`

这是跨模块使用的通用工具集合，主要公共符号如下。

- 解析和规范化：`parse_marker`、`parse_requirement`、`normalize_name`、`split_filename`、`parse_name_and_version`、`get_extras`、`get_project_data`、`get_package_data`、`get_resources_dests`
- 分发导出和对象解析：`ExportEntry`、`get_export_entry`、`read_exports`、`write_exports`、`resolve`、`extract_by_key`
- 文件和归档：`FileOperator`、`convert_path`、`unarchive`、`zip_dir`、`iglob`、`is_in_directory`
- 临时目录和环境：`tempdir`、`chdir`、`socket_timeout`、`in_venv`、`get_executable`、`get_host_platform`、`get_platform`、`get_process_umask`
- 缓存和路径：`Cache`、`cached_property`、`get_cache_base`、`path_to_cache_dir`、`ensure_slash`
- 网络与配置：`parse_credentials`、`HTTPSHandler`、`HTTPSOnlyHandler`、`Transport`、`ServerProxy`、`PyPIRCFile`
- 其他可复用组件：`EventMixin`、`Sequencer`、`Progress`、`CSVReader`、`CSVWriter`、`Configurator`、`SubprocessMixin`、`proceed`、`is_string_sequence`

## 使用边界

- `index` 和默认 locator 会访问索引地址，调用它们时需要由上层工具决定网络、证书和凭据策略。本文只记录接口，没有发起网络请求。
- `distlib` 本身是底层库，不提供面向终端用户的完整安装命令行工具。安装器、构建器或其他上层工具负责组合这些 API。
- `__all__` 在部分模块中定义了最明确的导出集合，其他没有以下划线开头的源码符号仍可能是实现辅助接口，使用时应优先依照参考文档。

## 示例一：本地基础用法

示例文件是 `examples_local/ex01_basic.py`。它把当前检出的项目根目录放到 `sys.path` 首位，因此运行时导入的是本地 `distlib/`。示例演示了读取版本号、规范化项目名、解析 requirement，以及用 `NormalizedMatcher` 判断版本是否满足约束。示例不访问网络。

运行命令如下，`PYTHONDONTWRITEBYTECODE=1` 用来避免运行示例时生成字节码文件。

```text
PYTHONDONTWRITEBYTECODE=1 python3 examples_local/ex01_basic.py
```

实际输出如下。

```text
distlib version: 0.4.6.dev0
normalized name: demo-pkg
parsed requirement: Demo_Pkg >= 1.0
matches 1.2.3: True
matches 0.9: False
```

## 示例二：元数据、extras 与环境标记

示例文件是 `examples_local/ex02_more.py`。它使用 `Metadata(mapping=...)` 创建内存中的分发元数据，调用 `validate()` 校验内容，再通过 `get_requirements` 的 `extras` 和 `env` 参数筛选依赖，最后用 `markers.interpret` 单独解释一个环境标记。示例数据全部写在脚本中，不读取凭据、不访问网络。

运行命令如下。

```text
PYTHONDONTWRITEBYTECODE=1 python3 examples_local/ex02_more.py
```

实际输出如下。

```text
name and version: demo-package-1.2.3
default requirements on Python 3.11: ['core-lib>=1', 'modern-lib']
feature requirements on Python 3.11: ['core-lib>=1', 'modern-lib', 'feature-lib']
feature requirements on Python 3.7: ['core-lib>=1', 'feature-lib']
marker on Python 3.7: False
```

## 示例三：边界输入与异常

示例文件是 `examples_local/ex03_edge.py`。它检查空 requirement、注释 requirement、特殊项目名、空名称、非法版本和空或不完整的环境标记。预期的解析异常会被捕获并打印异常类型与消息，便于观察 API 对边界输入的处理。

运行命令如下。

```text
PYTHONDONTWRITEBYTECODE=1 python3 examples_local/ex03_edge.py
```

实际输出如下。

```text
empty requirement '' -> None
comment requirement '# comment' -> None
malformed requirement 'bad requirement ???' -> SyntaxError: invalid requirement: requirement ???
special project name 'My_Pkg.Name--Extra' -> 'my-pkg-name-extra'
plus in project name 'pkg+meta' -> 'pkg+meta'
empty project name '' -> ''
invalid version '1..2' -> UnsupportedVersionError: Not a valid version: 1..2
empty version '' -> UnsupportedVersionError: Not a valid version: 
empty marker '' -> SyntaxError: Unable to interpret marker syntax: : unexpected end of input
malformed marker 'python_version >=' -> SyntaxError: Unable to interpret marker syntax: python_version >=: unexpected end of input
```

## 示例四：安装前的依赖规划

示例文件是 `examples_local/ex04_real.py`。它模拟安装器拿到三个分发及其 `run_requires` 后的检查流程，使用 `make_graph` 构造依赖图，再用 `topological_sort` 生成安装顺序、用 `get_required_dists` 得到应用的依赖闭包，并报告缺失依赖和循环依赖。所有分发元数据都在内存中构造，因此不扫描当前环境，也不访问网络。

运行命令如下。

```text
PYTHONDONTWRITEBYTECODE=1 python3 examples_local/ex04_real.py
```

实际输出如下。

```text
install order: ['core-lib', 'plugin-lib', 'demo-app']
demo-app dependency closure: ['core-lib', 'plugin-lib']
missing requirements: none
cycles: none
dependency edges:
  core-lib -> none
  demo-app -> core-lib [core-lib>=1], plugin-lib [plugin-lib>=2]
  plugin-lib -> core-lib [core-lib>=1]
```

## 示例五：与标准库组合生成文件清单

示例文件是 `examples_local/ex05_compose.py`。它用标准库 `tempfile` 和 `pathlib` 创建临时项目，使用 distlib 的 `iglob` 扫描文件、标准库 `hashlib` 计算摘要、`json` 读取数据文件，再用 distlib 的 `zip_dir` 和标准库 `zipfile` 检查归档内容。输出中的路径均为临时项目的相对路径，摘要截取前 12 个字符以便阅读。

运行命令如下。

```text
PYTHONDONTWRITEBYTECODE=1 python3 examples_local/ex05_compose.py
```

实际输出如下。

```text
{
  "archive_entries": [
    "README.txt",
    "pkg/__init__.py",
    "pkg/data.json"
  ],
  "data_kind": "example",
  "files": [
    {
      "path": "README.txt",
      "sha256_prefix": "c6919caefe9c"
    },
    {
      "path": "pkg/__init__.py",
      "sha256_prefix": "09cbf5ae13a6"
    },
    {
      "path": "pkg/data.json",
      "sha256_prefix": "60fd7c2725a5"
    }
  ],
  "normalized_project": "demo-project"
}
```

## 示例六：不常用的选项和参数

示例文件是 `examples_local/ex06_options.py`。它展示了 `Manifest(base=...)` 指定根目录，使用 `process_directive` 的 `recursive-include`、`global-include` 和 `prune` 指令，使用 `Manifest.sorted(wantdirs=True)` 把目录也纳入结果，使用 `iglob` 的花括号集合模式，以及调用 `path_to_cache_dir(..., use_abspath=False)` 保留相对路径处理方式。所有文件都在临时目录中创建。

运行命令如下。

```text
PYTHONDONTWRITEBYTECODE=1 python3 examples_local/ex06_options.py
```

实际输出如下。

```text
manifest files: ['docs/guide.txt', 'src/a.py', 'top.txt']
manifest files and dirs: ['.', 'docs', 'docs/guide.txt', 'src', 'src/a.py', 'top.txt']
brace glob matches: ['docs/guide.txt', 'top.txt']
relative cache key: build--output.cache
```

## 内部实现

以下内容来自对源码实现的阅读，描述的是当前版本的主要数据结构和算法路径。

### 解析器和版本对象

- `distlib.util.parse_requirement` 是手写的顺序解析器。它先读项目名，再按顺序处理 extras、版本约束或 URI、分号后的 marker，并返回一个 `Container`，其中包含 `name`、`extras`、`constraints`、`marker`、`url` 和规范化后的 `requirement`。`parse_marker` 使用递归下降结构解析 `and`、`or`、括号和比较表达式，结果是带有 `op`、`lhs`、`rhs` 的嵌套字典树。
- `distlib.markers.Evaluator` 把 marker 运算符映射到函数，解释时先复制默认环境上下文，再合并调用者提供的上下文。版本相关的 marker 会转成版本对象后比较，普通值则按字符串或集合运算处理。
- `Version` 实例保存原始 `_string` 和可比较的 `_parts` 元组，比较和哈希都基于 `_parts`。PEP 440 的 `_pep_440_key` 把版本分成 epoch、release、pre、post、dev、local 六段，并用特殊哨兵控制开发版、预发行版、正式版和后发行版的顺序。release 尾部的零会被裁剪，因此 `1.2` 与 `1.2.0` 相等，同时 `NormalizedVersion` 另存完整的 `_release_clause` 以支持前缀匹配。
- `Matcher` 把 requirement 变成 `(operator, constraint, prefix)` 元组，并通过运算符表分派匹配函数。`NormalizedMatcher` 额外处理本地版本、`== 1.2.*` 前缀和 `~=` 兼容约束。legacy 方案把数字片段零填充、文字片段加前缀后比较，semantic 方案则使用主版本、次版本、补丁版本、预发行标识和 build 标识组成的元组。

### 元数据和依赖图

- `LegacyMetadata` 以 `_fields` 字典保存规范化后的包头字段名。字段名通过 `_ATTR2FIELD` 在属性名和包头名之间转换，列表字段、元组字段和多行字段在读写时分别处理。写出时先根据字段集合选择可用的 metadata 版本，再把描述文本按该版本的折行规则写入。
- `Metadata` 优先把 2.0 JSON 格式放在 `_data` 中。如果输入不是该版本，则回退到 `LegacyMetadata`。它通过 `__getattribute__` 和 `__setattr__` 把常用属性映射到 JSON 键或 legacy 字段。现代依赖用字典列表表示，每项有 `requires`，可选的 `extra` 或 `environment`。`get_requirements` 先筛选 extras，再调用 marker 解释器筛选环境，最后递归展开 build、dev、test 等特殊 extras。
- `DistributionPath` 为普通 `dist-info` 和可选的 `egg-info` 各维护一个 `_Cache`。缓存同时按路径和规范化名称索引，并用 `generated` 标记是否已经扫描。扫描路径时通过 `resources.finder_for_path` 遍历容器，读取 `pydist.json`、`metadata.json` 或 `METADATA`，并用已见路径集合消除符号链接造成的重复结果。
- `DependencyGraph` 使用 `adjacency_list` 保存“分发到其依赖”的 `(distribution, requirement)` 边，`reverse_list` 保存反向邻接关系，`missing` 保存无法匹配的 requirement。`make_graph` 先建立名称到 `(version, distribution)` 的提供者表，再用当前 version scheme 匹配每条依赖。`topological_sort` 反复删除出度列表为空的节点并从其他列表中移除它们，最终仍留在副本中的节点就是循环部分。`get_required_dists` 和 `get_dependent_dists` 使用邻接表和集合做去重遍历。

### 文件清单、资源和缓存

- `Manifest.findall` 用栈遍历目录树，把常规文件和指向常规文件的符号链接记录为绝对路径。`files` 是当前选中的路径集合，`allfiles` 是扫描得到的全集。Manifest 指令被拆成动作、模式和可选目录前缀，再由 `_translate_pattern` 把 distutils 风格 glob 转成正则。`anchor` 控制是否只匹配根目录，`prefix` 支持递归包含或排除，`sorted(wantdirs=True)` 会从文件路径反推出所有父目录。
- 资源查找器按 loader 类型注册在 `_finder_registry`，按包名缓存于 `_finder_cache`。文件系统 finder 直接映射路径并用 `os.listdir` 枚举子资源。zip finder 把 zip 中的条目名预先排序，用 `bisect` 判断条目是否存在、是否为容器以及定位直接子项，因此不需要逐个扫描整个压缩包。`Resource` 的 `bytes`、`size` 和 `file_path` 都是惰性缓存属性，zip 中需要真实文件名时由 `ResourceCache` 提取到缓存目录。
- `cached_property` 第一次访问时调用函数，并把结果写回实例属性，后续访问绕过描述符。通用 `Cache` 将资源前缀编码为路径目录，`clear` 删除缓存内容但保留缓存根目录。
- `FileOperator` 统一处理复制、写文件、权限和字节码操作。开启 `record` 后会记录写入文件和新建目录，`commit` 返回记录并重置状态，`rollback` 逆序删除目录和已写文件，供 Wheel 安装在校验或写入失败时回滚。

### Wheel 和脚本

- `Wheel` 从文件名解析 name、version、build tag、Python tag、ABI 和架构标签。构建时先收集 `.data` 目录、库目录和 `.dist-info` 目录中的归档项，再按归档路径排序，计算每个文件的哈希和大小写入 `RECORD`，最后生成 zip。`WHEEL` 文件中的 `Root-Is-Purelib` 和 `Tag` 记录安装目标和兼容标签。
- 安装 Wheel 时先读取 `RECORD`，逐个检查压缩包条目的声明大小和 digest，再把 `.data` 下的内容映射到 headers、scripts、data 或 purelib/platlib 目标。输出路径会用 `is_in_directory` 检查，防止归档成员逃出目标目录。写入由带记录功能的 `FileOperator` 执行，脚本先抽取到临时工作目录以便 shebang 调整。
- `ScriptMaker` 通过 `ExportEntry` 将 `name = module:function` 转成模板文本。它默认生成无后缀和 `X.Y` 变体，也可以按实例配置变体集合。POSIX 下 shebang 过长、包含空格或指向脚本时，会退回到 `#!/bin/sh` 加 exec 技巧的多行形式。Windows 下则可把脚本内容和 shebang 放入原生 launcher 的 zip 载荷。

### 定位、网络和安全检查

- `Locator` 的 `_cache` 按项目名缓存“版本到 Distribution”的字典，同时保留 `urls` 和 `digests` 两个辅助映射。`locate` 创建当前 version scheme 的 matcher，筛选可满足约束的版本，排除预发行版本后按 scheme key 排序并选择最大者。`AggregatingLocator` 在 `merge=False` 时只接受第一个真正满足约束的 locator，避免较早的低版本结果阻止后续 locator 查询。
- `SimpleScrapingLocator` 用页面缓存、已见 URL 集合和队列协调抓取。工作线程从队列取 URL，解析页面链接，先尝试把链接转换为可下载分发，再按同源、协议、rel 属性、平台和私有地址规则决定是否继续入队。压缩响应在解压时限制最大输出大小，避免恶意索引造成无界内存增长。
- `unarchive` 在解压前把成员路径解析到真实路径，并检查其仍位于目标目录内。tar 的符号链接和硬链接会单独记录和复查，因为后出现的链接可能改变先前路径的解析结果。Wheel 安装也执行同类的目录边界检查，且会校验 RECORD 中的大小和摘要。
