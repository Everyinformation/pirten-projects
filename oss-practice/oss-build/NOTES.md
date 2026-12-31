# `build` 源码阅读笔记

## 解决的问题

`build` 是一个面向 PEP 517/518 的 Python 构建前端。它读取项目中的
`pyproject.toml`，找到构建后端，通过标准后端 hook 生成源码分发包（sdist）和
二进制 wheel。这样调用方不需要直接依赖某个后端的命令行接口。

库重点处理了以下工作。

- 解析并校验 `[build-system]`。缺少 `pyproject.toml` 或 `build-system` 时使用
  setuptools legacy backend 的兼容默认值，也支持 `backend-path`。
- 默认创建隔离的虚拟环境，安装项目声明的构建依赖和后端额外依赖，再调用后端。
  隔离环境可以使用 `pip` 或可选的 `uv` 安装器，也可以显式关闭隔离。
- 通过 PEP 517 hook 查询构建依赖、检查当前环境的依赖、准备 metadata、构建
  sdist、wheel 或 editable 分发包。
- 将后端配置项传递给 hook，提供构建失败、后端失败、非法构建配置和可能的配置拼写
  错误对应的异常或警告。
- 提供命令行入口。默认先从项目生成 sdist，再从该 sdist 生成 wheel，也能单独生成
  指定分发包或把 wheel metadata 以 JSON 输出。

README 将项目概括为 “A simple, correct Python build frontend”。源码中的版本是
`1.6.1`。

## 公开 Python API

### 顶层 `build` 模块

以下名称由 `build.__all__` 导出。

- `ProjectBuilder`
  - `ProjectBuilder(source_dir, python_executable=sys.executable, runner=...)` 创建
    PEP 517 构建器。`source_dir` 必须是包含 `pyproject.toml` 或 `setup.py` 的目录。
  - `ProjectBuilder.from_isolated_env(env, source_dir, runner=...)` 使用一个
    `IsolatedEnv` 提供的 Python 解释器和环境变量包装器创建构建器。
  - 属性 `source_dir`、`python_executable`、`build_system_requires` 分别返回项目
    目录、调用后端的解释器和 `build-system.requires`（或兼容默认值）。
  - `get_requires_for_build(distribution, config_settings=None)` 调用后端查询目标
    分发包的额外构建依赖，返回 `set[str]`。
  - `check_dependencies(distribution, config_settings=None)` 检查构建系统依赖和后端
    额外依赖，返回未满足依赖链的集合，元素类型是 `tuple[str, ...]`。
  - `prepare(distribution, output_directory, config_settings=None)` 准备 metadata，
    返回 metadata 目录的完整路径。后端缺少对应 hook 时返回 `None`。
  - `build(distribution, output_directory, config_settings=None, metadata_directory=None)`
    构建目标分发包，返回生成文件的完整路径。
  - `metadata_path(output_directory, config_settings=None)` 获取 wheel metadata 目录。
    优先使用 `prepare_metadata_for_build_wheel`，缺少该 hook 时先构建 wheel 再提取
    `.dist-info` 内容。
- `check_dependency(req_string, ancestral_req_strings=(), parent_extras=frozenset())`
  递归检查一个 PEP 508 依赖及其传递依赖，迭代产生未满足依赖链。
- 异常和警告
  - `BuildException` 表示 build 在自身校验或流程中无法继续。
  - `BuildBackendException` 表示后端操作失败，原始异常保存在 `.exception`。
  - `BuildSystemTableValidationError` 是 `BuildException` 的子类，表示
    `pyproject.toml` 的 `[build-system]` 无效。
  - `FailedProcessError` 表示创建或准备过程中的子进程失败，原始
    `CalledProcessError` 保存在 `.exception`。
  - `TypoWarning` 表示检测到疑似拼写错误的配置键。
- `ConfigSettingsType` 是配置项映射类型，值可以是字符串或字符串序列。
- `DistributionType` 是分发类型字面量，取值为 `sdist`、`wheel` 或 `editable`。
- `RunnerType` 是后端子进程运行器类型。运行器接收命令、工作目录和额外环境变量。
- `__version__` 返回库版本字符串。

### `build.env` 模块

- `IsolatedEnv` 是隔离环境协议，要求提供 `python_executable` 属性和
  `make_extra_environ()` 方法。
- `DefaultIsolatedEnv(installer='pip', path=None)` 是默认隔离环境实现，也是上下文
  管理器。
  - `installer` 支持 `pip` 和 `uv`。默认是 `pip`。
  - `path` 为空时使用临时目录。指定路径必须为空。
  - 属性 `path` 返回环境目录，属性 `python_executable` 返回环境中的 Python。
  - `make_extra_environ()` 返回调用后端所需的额外环境变量。
  - `install(requirements, constraints_txt_path=None)` 在环境中安装 PEP 508 构建依赖。
  - `installed_versions(requirements)` 返回已安装依赖的规范化名称到版本的映射。
  - 临时环境在退出时清理。固定路径在成功退出时清理，异常退出时保留以便检查。
  - 新建环境本身是空的。使用 `ProjectBuilder.from_isolated_env` 前，调用方需要先
    安装 `builder.build_system_requires` 和目标分发包的额外依赖。

模块还定义了 `Installer` 类型和值集合 `INSTALLERS`，其可用安装器是 `pip` 和
`uv`。它们没有从顶层 `build` 模块重新导出。

### `build.util` 模块

- `project_wheel_metadata(source_dir, isolated=True, *, runner=...)` 返回项目的
  `importlib.metadata.PackageMetadata`。隔离模式会创建 `DefaultIsolatedEnv` 并安装
  必要依赖，非隔离模式直接使用当前环境。它沿用 `ProjectBuilder.metadata_path`
  的 metadata hook 和构建 wheel 回退逻辑。

### `build.__main__` 模块

- `main_parser()` 创建命令行参数解析器。
- `main(cli_args, prog=None)` 解析参数并执行构建流程。

安装后有两个等价的命令入口。

- `python -m build`
- `pyproject-build`

常用参数包括 `--sdist`、`--wheel`、`--metadata`、重复使用的 `-C` 配置项、
`--config-json`、`--installer pip|uv`、`--no-isolation`、`--skip-dependency-check`、
`--outdir`、`--env-dir`、`--sdist-extract-dir`、`--dependency-constraints-txt` 和
`--report`。`--report` 会写出包含文件名、绝对路径、分发类型、大小和 SHA-256 的
JSON 报告。

## API 边界

带下划线的模块和名称，例如 `build._builder`、`build._util`、`build._ctx` 以及
`build._types`，属于实现细节。虽然异常类、类型别名和 `check_dependency` 的实现位于
这些模块中，但对外使用时应优先从 `build` 导入顶层导出名称。命令行模块中用于实现
解析、sdist 解包、metadata 读取和报告写入的下划线函数同样不是稳定的公开 API。

## 示例一：最基本的 wheel 构建

示例脚本位于 `examples_local/ex01_basic.py`。它把仓库内的
`tests/packages/test-setuptools` 复制到临时目录，创建 `ProjectBuilder`，然后调用
`builder.build('wheel', output_directory)`。复制到临时目录是为了不修改测试项目，
`quiet_subprocess_runner` 让示例输出集中在示例自己的结果上。

在当前目录使用本地源码运行时，命令如下。当前执行环境没有全局安装
`pyproject_hooks`，所以运行时额外使用了 pip 自带的本地 vendored 依赖路径，没有联网。

```console
$ PYTHONPATH="$PWD/src:/usr/lib/python3/dist-packages/pip/_vendor" python3 examples_local/ex01_basic.py
source: tests/packages/test-setuptools
build-system.requires: ['setuptools >= 42.0.0']
built: test_setuptools-1.0.0-py3-none-any.whl
```

实际输出表明，构建器读取了项目的构建依赖，并成功生成了 wheel。构建产物位于临时
目录，脚本结束后会自动删除。

## 示例二：使用隔离环境构建

示例脚本位于 `examples_local/ex02_more.py`。它把一个没有外部构建依赖的本地后端
复制到临时目录，使用 `DefaultIsolatedEnv` 创建隔离环境，再通过
`ProjectBuilder.from_isolated_env` 创建构建器。示例显式执行
`environment.install(builder.build_system_requires)`，然后调用
`builder.build('wheel', output_directory)`。

运行命令如下。`PYTHONDONTWRITEBYTECODE=1` 用来避免示例导入本地源码时产生缓存文件，
`PYTHONPATH` 保证优先使用当前目录的 `src/build`，并提供当前环境中已有的本地
`pyproject_hooks` vendored 依赖。

```console
$ PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/src:/usr/lib/python3/dist-packages/pip/_vendor" python3 examples_local/ex02_more.py
source: tests/packages/test-no-prepare
isolated: True
built: test_no_prepare-1.0.0-py3-none-any.whl
```

实际输出证明后端调用使用了独立的 Python 解释器，并成功生成了 wheel。隔离环境和
构建目录都在临时目录中，脚本退出后自动清理。

## 示例三：边界输入和异常

示例脚本位于 `examples_local/ex03_edge.py`，覆盖几种不需要联网的边界情况。

- `DefaultIsolatedEnv.install([])` 对空依赖集合直接返回。
- 含换行的非法构建依赖会抛出 `BuildException`。
- 含空格和 Unicode 字符的项目目录可以被 `ProjectBuilder` 识别。
- `build-system.requires` 不是字符串数组时会抛出
  `BuildSystemTableValidationError`。
- 将普通文件作为源目录会抛出 `BuildException`。

运行命令和实际输出如下。临时项目在脚本结束后删除，`PYTHONDONTWRITEBYTECODE` 避免
导入本地源码时产生缓存文件。

```console
$ PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/src:/usr/lib/python3/dist-packages/pip/_vendor" python3 examples_local/ex03_edge.py
empty requirements: accepted
invalid requirement: BuildException
special path: project 名 with spaces
malformed build-system: BuildSystemTableValidationError: Failed to validate `build-system` in pyproject.toml: `requires` must be an array of strings
non-directory source: BuildException
```

这些结果表明空输入是无操作，非法依赖和非法项目配置会在调用后端前被拒绝，特殊
字符路径可以正常解析。

## 示例四：CI 发布构建检查

示例脚本位于 `examples_local/ex04_real.py`，模拟一个小型 CI 发布步骤。脚本先把
项目复制到临时工作区，使用 `ProjectBuilder.check_dependencies('wheel')` 检查构建
依赖。依赖满足后，它连续调用 `builder.build` 生成 sdist 和 wheel，并打印适合 CI
日志的构建摘要。任何未满足依赖都会让脚本抛出错误并停止构建。

运行命令和实际输出如下。

```console
$ PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/src:/usr/lib/python3/dist-packages/pip/_vendor" python3 examples_local/ex04_real.py
project: tests/packages/test-setuptools
build-system.requires: ['setuptools >= 42.0.0']
dependency check: passed
artifacts:
- test_setuptools-1.0.0.tar.gz
- test_setuptools-1.0.0-py3-none-any.whl
```

构建使用临时复制品和临时输出目录，因此不会改写仓库中的测试项目。这个流程对应
真实发布任务中的依赖预检和双格式产物生成。

## 本地 unittest 覆盖

根目录的 `test_local.py` 使用标准库 `unittest`，覆盖了基本 wheel 构建、构建依赖
检查、`metadata_path` 在缺少 metadata hook 时的 wheel 回退、非隔离 metadata 工具、
`DefaultIsolatedEnv`、缺失依赖报告、非法 `[build-system]` 和非目录源路径。
边界测试还覆盖空依赖、`config_settings=None`、被环境标记跳过的依赖、空目录源和较大
配置值。错误路径测试还覆盖非法依赖、TOML 解析失败、缺失 backend 路径、后端不可用、
输出路径冲突和后端返回非法文件名。

在当前目录运行的命令如下。`PYTHONPATH` 让测试优先导入本地 `src/build`，并提供当前
环境已有的本地 `pyproject_hooks` vendored 依赖。

```console
$ PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/src:/usr/lib/python3/dist-packages/pip/_vendor" python3 -m unittest -q test_local.py
----------------------------------------------------------------------
Ran 19 tests in 1.415s

OK
```

另外，测试调用 `ex05_compose.main()` 校验 wheel metadata 的 JSON 摘要，并调用
`ex06_options.main()` 校验选项报告摘要。

本次运行通过了 19 个测试。所有构建项目和输出都在测试创建的临时目录中。

## 示例五：组合标准库检查 wheel

示例脚本位于 `examples_local/ex05_compose.py`。它先用 `ProjectBuilder` 构建 wheel，
再组合使用标准库模块处理产物。

- `pathlib` 和 `tempfile` 管理临时项目与输出目录。
- `zipfile` 找到 wheel 中的 `.dist-info/METADATA`。
- `email.parser.Parser` 解析 metadata 中的名称和版本。
- `hashlib` 计算 metadata 内容的 SHA-256。
- `json` 输出机器可读的构建摘要。

metadata 内容的摘要不受 zip 文件时间戳影响，因此示例输出可重复。运行命令和实际
输出如下。

```console
$ PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/src:/usr/lib/python3/dist-packages/pip/_vendor" python3 examples_local/ex05_compose.py
{"artifact": "test_no_prepare-1.0.0-py3-none-any.whl", "members": 1, "metadata": {"Name": "test-no-prepare", "Version": "1.0.0"}, "metadata_sha256": "a1c6c53a55dea1e78d5203d21f4d67caeba6d0fa5b3eabced892bf09ff608193"}
```

wheel 和临时项目都在临时目录中，脚本结束后自动清理。

## 示例六：较少使用的 CLI 选项

示例脚本位于 `examples_local/ex06_options.py`，通过 `build.__main__.main` 组合使用
以下 CLI 选项。

- `--no-isolation` 使用当前解释器执行构建。
- `--skip-dependency-check` 跳过非隔离模式下的依赖预检。
- `--outdir` 指定临时输出目录。
- `--report` 生成机器可读的构建报告。
- `--config-json` 传递嵌套配置对象。

脚本读取报告中的版本、产物名称和类型，并隐藏普通 CLI 进度输出。运行命令和实际
输出如下。

```console
$ PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/src:/usr/lib/python3/dist-packages/pip/_vendor" python3 examples_local/ex06_options.py
options: --no-isolation --skip-dependency-check --outdir --report --config-json
report-version: 1.0
artifact: test_setuptools-1.0.0-py3-none-any.whl (wheel)
```

项目、输出目录和报告文件都在临时目录中，脚本结束后自动清理。

## 示例七：Unicode 路径和中文 metadata

示例脚本位于 `examples_local/ex07_unicode.py`。它把测试项目复制到名为
`项目 中文 with spaces` 的目录，修改临时项目的包名和描述为中文，再用
`ProjectBuilder` 构建 wheel。脚本用 UTF-8 读取 wheel 中的 `METADATA`，并通过
`json.dumps(..., ensure_ascii=False)` 保留中文输出。

运行命令和实际输出如下。

```console
$ PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/src:/usr/lib/python3/dist-packages/pip/_vendor" python3 examples_local/ex07_unicode.py
source-directory: 项目 中文 with spaces
artifact: 示例包-1.0.0-py3-none-any.whl
{"Description": "用于演示中文元数据", "Name": "示例包"}
```

这表明项目路径、wheel 文件名、metadata 字段和 JSON 输出都能保留 Unicode 内容。
所有文件仍位于临时目录，脚本结束后自动清理。

## 内部实现

### 模块和核心数据结构

实现拆分在带下划线的模块中。`_builder.py` 负责 PEP 517 后端调用，`_util.py` 负责
依赖遍历，`env.py` 负责隔离环境，`_ctx.py` 负责上下文日志和子进程，`__main__.py`
负责 CLI 编排。各模块的 `__lazy_modules__` 记录可延后导入的模块，减少普通导入时的
开销。

`_types.py` 定义了实现中反复使用的类型。`Distribution` 是 `sdist`、`wheel`、
`editable` 三值字面量，`ConfigSettings` 是字符串到字符串或字符串序列的映射，
`StrPath` 接受字符串和 `os.PathLike`。解码后的 TOML 和 JSON 分别用递归的
`TOMLValue`、`JSONValue` 类型表示。`SubprocessRunner` 是后端子进程运行器协议。

`ProjectBuilder` 将校验后的 `[build-system]` 保存为一个 `TypedDict` 形状的映射，
包含 `requires`、`build-backend` 和可选的 `backend-path`。同时保存后端名称、绝对的
源目录、后端解释器，以及 `pyproject_hooks.BuildBackendHookCaller` 实例。

### `ProjectBuilder` 的初始化和后端调用

1. 构造函数先把源目录转为绝对路径，再要求它是目录并且含有 `pyproject.toml` 或
   `setup.py`。
2. `_read_pyproject_toml` 用 `tomllib` 读取文件。文件缺失时返回空映射，权限错误和
   TOML 语法错误转换为 `BuildException`。
3. `_parse_build_system_table` 逐项检查表的类型。缺少整个表时注入 setuptools
   legacy backend 和 `setuptools >= 40.8.0`。表存在但缺少 `requires`、含非字符串数组、
   非字符串 backend、非字符串数组 `backend-path` 或未知键时抛出
   `BuildSystemTableValidationError`。疑似拼写错误通过
   `difflib.SequenceMatcher` 与期望键比较，达到 0.8 相似度时发出 `TypoWarning`。
4. `backend-path` 的每一项都相对源目录解析，并在创建 hook caller 前确认是已有目录。
5. `from_isolated_env` 使用隔离环境的 Python，并通过 `_wrap_subprocess_runner` 把
   `make_extra_environ()` 返回的变量和后端调用的额外变量合并。

每次 hook 调用都在 `_handle_backend` 上下文中进行。后端不可用、子进程非零退出和
其他后端异常分别包装为 `BuildBackendException`，原始异常保存在 `.exception`。输出
目录在 `_call_backend` 中创建，后端返回值必须是单一 basename，空字符串、`.`、`..`
或含目录分隔的返回值都会被拒绝，避免后端把文件写到输出目录之外。

`metadata_path` 先调用 `prepare_metadata_for_build_wheel`。后端没有这个可选 hook 时，
它改为构建 wheel，再扫描 zip 内容，要求恰好找到一个一级目录下的
`.dist-info/METADATA`。随后只提取该 dist-info 前缀的成员，并返回目录路径。

### 依赖检查算法

`check_dependency` 调用 `_check_dependency` 递归遍历依赖图。每个节点先用
`packaging.Requirement` 解析，并用规范化后的字符串作为稳定键。

- `ancestral_req_strings` 保存当前递归路径。再次遇到路径中的键时跳过该循环，但不
  丢弃其他祖先分支可能产生的未满足项。
- `seen` 只记住已经完整满足的节点。这样菱形依赖图的共享子树只遍历一次，未满足
  节点不会被错误缓存。
- 带 marker 的依赖会用空 extra 和父依赖传入的 extras 分别求值，所有候选 extra
  都不满足时把该依赖视为已满足。
- 依赖从 `importlib.metadata` 查找。找不到包或版本不符合 specifier 时，生成一条
  由祖先到当前节点组成的 tuple。已安装包的 `Requires-Dist` 会继续递归检查。

### 隔离环境和安装后端

`DefaultIsolatedEnv` 是 `IsolatedEnv` 协议的具体实现。进入上下文时，它为临时路径
或调用方给出的固定路径创建目录，并以 0700 权限管理固定位置。`installer='pip'` 选择
`_PipBackend`，`installer='uv'` 选择 `_UvBackend`。临时环境总会在退出时删除，固定
路径在成功退出时删除，在异常退出时保留以便诊断。

`_PipBackend` 在没有可用外层 pip 且自身的 `virtualenv` 依赖满足时使用
`virtualenv`。其他情况下使用标准库 `venv`，必要时用外层 pip 补齐最低 pip 版本，
并卸载环境中隐式带入的 setuptools。安装依赖时把
PEP 508 需求写入临时 requirements 文件，再把 constraints 文件作为 `-c` 传给 pip。
`_UvBackend` 创建不带 pip 的 venv，寻找 Python 模块提供的 uv 或 PATH 中的 uv，随后
调用 `uv pip install`。

`DefaultIsolatedEnv.install` 先要求每个需求是单行且能被 `Requirement` 解析，再委托
后端安装。`installed_versions` 直接扫描隔离环境的 `purelib` 元数据，并用
`canonicalize_name` 将需求名和已安装分发名规范化，避免为版本日志再次启动子进程。
`_find_executable_and_scripts` 根据 `sysconfig` 的 venv、Debian 兼容或默认 scheme
定位 Python、脚本目录和 purelib。

### CLI 的构建选择和文件处理

`main_parser` 将参数存入 `_CliArgs`。重复的 `-v` 和 `-q` 通过计数 action 调整 verbosity，
重复的 `-C` 由 `_parse_config_settings` 合并为字符串或字符串列表，
`--config-json` 则要求解析结果是对象。`_select_build` 根据输入是否为 sdist 或 wheel、
是否请求 metadata 以及 `--sdist`、`--wheel` 选择不同的构建函数。没有显式分发类型时，
`build_package_via_sdist` 先构建 sdist，再从解包后的源码构建 wheel。

`_prepare_sdist_archive` 先用文件名解析器检查 sdist 名称，再对 tar 成员应用
`tarfile.data_filter`。它要求所有成员属于同一个顶层目录，并且存在该目录下的
`PKG-INFO`，以拒绝路径穿越、多个顶层目录和伪造的源码包。`_extract_sdist` 在未指定
目录时使用临时目录并在 finally 中删除，指定目录时复用它并先清理同名顶层目录。

`--metadata` 对 wheel 输入直接读取唯一的 `.dist-info/METADATA`，对源码输入则在
隔离构建环境中调用 `metadata_path`。`--report` 使用两个 `TypedDict` 描述 schema，
以 64 KiB 分块计算每个产物的 SHA-256，并先写到报告目录中的临时文件，最后用
`os.replace` 原子替换目标报告。

### 日志、verbosity 和错误传播

`_ctx.LOGGER` 与 `_ctx.VERBOSITY` 是 `ContextVar`。CLI 初始化当前上下文的 logger，
后端库调用 `_ctx.log` 时不需要显式传递 logger。verbosity 大于零时，`run_subprocess`
用 `Popen` 合并并逐行转发输出，verbosity 不大于零时捕获输出并只在失败时记录命令和输出。
模块级 `log`、`verbosity` 通过 `__getattr__` 动态读取当前上下文的值。

异常类型保留了错误层次。`BuildException` 表示 build 自身无法继续，
`BuildSystemTableValidationError` 专门描述配置表错误，`BuildBackendException` 保存后端
原始异常，`FailedProcessError` 保存创建环境时的 `CalledProcessError`。这种包装使 CLI
可以把用户可读错误和调试所需的原始异常分开处理。
