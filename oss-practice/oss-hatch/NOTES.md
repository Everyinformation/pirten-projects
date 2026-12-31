# Hatch 与 Hatchling 源码笔记

## 解决什么问题

[Hatch](README.md) 把 Python 项目从创建到发布的常用操作放在同一套命令和配置中。项目可以声明所需的 Python 版本、依赖、环境矩阵和脚本。运行命令时，Hatch 按需创建环境、安装项目并同步依赖，让本地开发和持续集成可以复用相同的步骤。

[Hatchling](backend/README.md) 是独立的构建后端。它读取项目元数据和打包规则，生成源码包（sdist）、可安装的 wheel 或用于可编辑安装的 wheel，默认启用可复现构建。Hatch、pip 和 build 都可以调用它。Hatch 也能通过标准构建接口调用其他后端。

两个包的顶层 `__init__.py` 都为空。下文按使用者列出命令行入口、构建前端可调用的函数和插件扩展接口。

## 项目使用者 · 命令行

[`hatch`](src/hatch/cli/__init__.py) 和 `python -m hatch` 都进入 `hatch.cli:main`，由 Click 命令组 `hatch.cli.hatch` 分派。可用 `-p / --project` 选择项目，`-e / --env` 选择环境。下表省略开头的 `hatch`。

| 命令 | 用途 |
| --- | --- |
| `new`、`new --init` | 从模板创建项目，或初始化已有项目 |
| `status`、`project metadata [字段]` | 定位项目及配置文件，查看全部元数据或指定字段 |
| `version [版本或操作]` | 查看或更新项目版本，动态版本的写入取决于版本源 |
| `python show/find/install/update/remove` | 列出、定位、安装、更新或移除 Python 发行版 |
| `env show/create/find/remove/prune` | 查看、创建、定位、移除指定环境或清理全部环境 |
| `env run`、`run [环境:]命令`、`shell [环境]` | 在选定环境或矩阵中执行命令和脚本，或进入单个环境的交互式 Shell。`run` 也支持含 PEP 723 元数据的 Python 脚本 |
| `dep show table`、`dep show requirements`、`dep show sources`、`dep hash` | 按表格或需求列表查看依赖，检查依赖来源，计算依赖哈希 |
| `lock`、`dep lock`、`env lock [环境]`、`dep sync` | 前两个命令等价，默认锁定当前所选环境。`env lock` 不带环境名时处理所有启用锁定的环境。`dep sync` 按锁文件同步已启用锁定的环境 |
| `test` | 默认用 pytest 执行测试，支持多版本矩阵、并行和覆盖率统计 |
| `check`、`check code`、`check fmt`、`check types` | 执行全部检查，或分别检查代码、格式和类型。默认使用 Ruff 和 Pyrefly |
| `fmt` | 已弃用。修复代码和格式可分别用 `check code --fix`、`check fmt --fix` |
| `build`、`clean`、`publish` | 构建、清理、发布产物。默认构建 sdist 和 wheel，输出到 `dist/`，可发布到 PyPI 或其他索引 |
| `config explore/find/show/set/update/restore` | 打开配置所在目录、定位、查看、设置、更新或还原用户配置 |
| `self report/update/restore` | 生成问题报告，更新或还原 Hatch。后两项仅适用于二进制安装 |

表中斜杠分隔同级子命令，例如 `env show/create` 表示 `hatch env show` 和 `hatch env create`。

[`hatchling`](backend/src/hatchling/cli/__init__.py) 和 `python -m hatchling` 都进入 `hatchling.cli:hatchling`。子命令有 `build`（构建）、`metadata [字段]`（查看元数据）、`version [版本或操作]`（查看或更新版本）和 `dep synced`（检查已安装依赖是否满足要求，满足时退出码为 0）。

## 构建前端 · `hatchling.build`

在 `pyproject.toml` 中选择 Hatchling 的最小配置如下。

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
```

项目元数据放在 `[project]`。Hatch 专用配置可以放在 `[tool.hatch]` 下，也可以写进 `hatch.toml` 并省略 `tool.hatch` 前缀。两者同时存在时，后者覆盖前者的同名顶层配置项。

[`hatchling.build`](backend/src/hatchling/build.py) 以当前工作目录为项目根目录，实现 PEP 517 和 PEP 660 钩子。

| 函数签名 | 返回值 |
| --- | --- |
| `get_requires_for_build_sdist(config_settings=None)` | 构建源码包所需的额外依赖列表 |
| `get_requires_for_build_wheel(config_settings=None)` | 构建普通 wheel 所需的额外依赖列表 |
| `get_requires_for_build_editable(config_settings=None)` | 可编辑构建所需的额外依赖列表，含 `editables` |
| `build_sdist(sdist_directory, config_settings=None)` | 写入源码包，返回文件名 |
| `build_wheel(wheel_directory, config_settings=None, metadata_directory=None)` | 写入普通 wheel，返回文件名 |
| `build_editable(wheel_directory, config_settings=None, metadata_directory=None)` | 写入可编辑 wheel，返回文件名 |
| `prepare_metadata_for_build_wheel(metadata_directory, config_settings=None)` | 写入普通 wheel 的 `METADATA`，返回 `.dist-info` 目录名 |
| `prepare_metadata_for_build_editable(metadata_directory, config_settings=None)` | 写入可编辑 wheel 的 `METADATA`，返回 `.dist-info` 目录名 |

最后两个函数只在导入模块时环境中没有 `PIP_BUILD_TRACKER` 变量的情况下定义。构建函数返回的文件名不含目录。

## 插件作者 · 注册钩子与接口

[插件注册](docs/plugins/about.md) 使用 Pluggy。第三方插件通过 `[project.entry-points.hatch]` 声明钩子模块，用 `hatchling.plugin.hookimpl` 装饰注册函数。函数返回一个插件类或插件类列表，各类用 `PLUGIN_NAME` 标识。下表列出[后端](backend/src/hatchling/plugin/specs.py)和[项目管理端](src/hatch/plugin/specs.py)的注册函数。

| 注册函数 | 接口类 | 内置实现名 |
| --- | --- | --- |
| `hatch_register_builder` | `hatchling.builders.plugin.interface.BuilderInterface` | `sdist`、`wheel`、`binary`、`custom`、`app`（已弃用） |
| `hatch_register_build_hook` | `hatchling.builders.hooks.plugin.interface.BuildHookInterface` | `version`、`custom` |
| `hatch_register_metadata_hook` | `hatchling.metadata.plugin.interface.MetadataHookInterface` | `custom` |
| `hatch_register_version_source` | `hatchling.version.source.plugin.interface.VersionSourceInterface` | `regex`、`code`、`env` |
| `hatch_register_version_scheme` | `hatchling.version.scheme.plugin.interface.VersionSchemeInterface` | `standard` |
| `hatch_register_environment` | `hatch.env.plugin.interface.EnvironmentInterface` | `virtual`、`system` |
| `hatch_register_environment_collector` | `hatch.env.collectors.plugin.interface.EnvironmentCollectorInterface` | `default`、`custom` |
| `hatch_register_locker` | `hatch.env.lockers.interface.LockerInterface` | `pip`、`uv` |
| `hatch_register_publisher` | `hatch.publish.plugin.interface.PublisherInterface` | `index` |
| `hatch_register_template` | `hatch.template.plugin.interface.TemplateInterface` | `default` |

### 主要插件方法

- **构建与元数据**。构建器用 `get_version_api()` 提供构建方法。`build()` 在生成产物前后分别调用构建钩子的 `initialize()` 和 `finalize()`。元数据钩子用 `update()` 修改元数据。
- **版本**。版本源用 `get_version_data()` 读取版本，版本方案用 `update()` 计算新版本。若版本源支持写入，可调用其 `set_version()` 保存。
- **环境收集**。`get_initial_config()` 提供初始配置，`finalize_config()` 和 `finalize_environments()` 分别在矩阵展开前后调整配置。
- **环境管理**。`find()`、`exists()`、`create()`、`remove()` 管理环境。`install_project()` 和 `install_project_dev_mode()` 分别执行普通安装和开发模式安装。`dependencies_in_sync()` 检查依赖，`sync_dependencies()` 同步依赖。
- **依赖锁定**。`supports()` 判断环境是否受支持，`generate()` 生成锁文件，`in_sync()` 检查锁文件是否最新，`apply_lock()` 应用锁文件。
- **发布与模板**。发布器用 `publish(artifacts, options)` 发布产物。模板依次用 `initialize_config()`、`get_files()`、`finalize_files()` 准备新项目文件。

[`hatch.env.lockers`](src/hatch/env/lockers/__init__.py) 显式导出 `LockerInterface`、`PipLocker` 和 `UvLocker`。两种实现都能生成和检查 PEP 751 锁文件。当前只有使用 uv 的虚拟环境能通过内置 `UvLocker.apply_lock()` 按锁文件安装，`PipLocker.apply_lock()` 会抛出 `LockerUnsupportedError`。

[插件工具参考](docs/plugins/utilities.md) 还列出了 `BuilderConfig`、`get_reproducible_timestamp()`、`Application`、`Platform`、`EnvironmentContextFormatter`、`FileSystemContext` 及 `Source` 系列依赖来源类型。[`hatchling.builders.macos`](backend/src/hatchling/builders/macos.py) 显式导出 `process_macos_plat_tag(plat, /, *, compat)`，用于规范化 macOS 平台标签。

## 示例 01 · 预览新项目的名称

[`ex01_basic.py`](examples_local/ex01_basic.py) 从本仓库的 `src/hatch` 导入 `Project`，演示 [`hatch new`](src/hatch/cli/new/__init__.py) 的命名规则。`Project.canonicalize_name(name, strict=False)` 将名称转为小写，并把连续的空格、点、下划线和连字符合并为一个连字符。默认目录使用这个名称，Python 包名再将连字符换成下划线。示例只打印结果，不创建项目。

在仓库根目录运行的命令和实际输出如下。

```console
$ python3 -I -B -S examples_local/ex01_basic.py
项目名：My Demo_Lib
默认目录名：my-demo-lib
Python 包名：my_demo_lib
```

## 示例 02 · 组合条件筛选测试环境

[`ex02_more.py`](examples_local/ex02_more.py) 使用 [`hatch env run`](src/hatch/cli/env/run.py) 的筛选逻辑。示例在内存中将三个 Python 版本（3.10、3.11、3.12）与两类测试（单元测试、集成测试）组合成六个候选环境，无需创建虚拟环境。

[`hatch.utils.runner`](src/hatch/utils/runner.py) 中的 `parse_matrix_variables()` 将 `py` 解析为 `python`，将逗号分隔的版本解析为可选值集合。`select_environments(environments, include, exclude)` 组合两个条件，相当于 `-i py=3.11,3.12 -x suite=integration`。示例用断言验证选中的恰好是 Python 3.11 和 3.12 的单元测试环境。

在仓库根目录运行的命令和实际输出如下。

```console
$ python3 -I -B -S examples_local/ex02_more.py
候选环境数：6
选中环境数：2
test.py3.11-unit
test.py3.12-unit
```

## 示例 03 · 环境矩阵筛选的边界情况

[`ex03_edge.py`](examples_local/ex03_edge.py) 用三个模拟环境验证 [`hatch.utils.runner`](src/hatch/utils/runner.py) 的四种边界情况。

- 空元组 `()` 表示没有筛选条件，保留全部环境。
- `py=` 表示接受任意 Python 版本，但仍要求环境定义 `python` 变量。因此缺少该变量的 `test.docs` 被过滤掉。
- `py=3.13` 没有匹配项，`select_environments()` 返回空列表。
- 同时传入 `py=3.11` 和 `python=3.12` 时，`parse_matrix_variables()` 将别名 `py` 统一为 `python`，发现重复变量并抛出 `ValueError`。若要同时选择两个版本，可写成 `py=3.11,3.12`。

在仓库根目录运行，四项断言均通过。最后一行是示例捕获并打印的预期异常。

```console
$ python3 -I -B -S examples_local/ex03_edge.py
无筛选条件：['test.py3.11', 'test.py3.12', 'test.docs']
版本留空 py=：['test.py3.11', 'test.py3.12']
无匹配版本 py=3.13：[]
重复变量：ValueError('python')
```

## 示例 04 · 根据变更文件生成测试计划

[`ex04_real.py`](examples_local/ex04_real.py) 模拟一个网店项目的提交检查。它接收相对路径，用本地 Hatch 的 `parse_matrix_variables()` 和 `select_environments()` 从 Python 3.11、3.12 与单元测试、集成测试组成的四个环境中筛选任务。`--python` 可限定版本。不传路径时使用内置的示例变更。

示例自行定义了筛选规则。忽略 `README.md` 和 `docs/` 下的文档，改动 `tests/unit/` 或 `tests/integration/` 时选择对应套件，改动业务源码或其他文件时选择两套测试。仅改文档时直接结束，避免把空的 `suite=` 当成“全部套件”。

以下是三次离线运行的实际输出。脚本只分析路径字符串，输出的 `hatch run` 命令供预览，未创建环境或启动 pytest。

```console
$ python3 -I -B -S examples_local/ex04_real.py
变更文件：README.md、tests/unit/test_total.py
计划执行 2 项测试（仅预览）
hatch run test.py3.11-unit:pytest tests/unit
hatch run test.py3.12-unit:pytest tests/unit

$ python3 -I -B -S examples_local/ex04_real.py --python 3.12 src/shop/total.py
变更文件：src/shop/total.py
计划执行 2 项测试（仅预览）
hatch run test.py3.12-unit:pytest tests/unit
hatch run test.py3.12-integration:pytest tests/integration

$ python3 -I -B -S examples_local/ex04_real.py docs/usage.md
变更文件：docs/usage.md
仅文档变更，跳过测试。
```

## 示例 05 · 将 Hatch 脚本展开为 JSON 命令清单

[`ex05_compose.py`](examples_local/ex05_compose.py) 使用 Python 3.11 起提供的标准库 `tomllib` 解析内置的 TOML 示例，再把 `[tool.hatch]` 配置交给本地 Hatch 的 [`ProjectConfig`](src/hatch/project/config.py)。

配置中的 `verify = ["style", "test -v test_local"]` 引用了两个脚本。`config.scripts["verify"]` 按顺序展开 `style` 的两条命令，并将 `-v test_local` 追加到 `test` 的命令末尾。最后用标准库 `json.dumps()` 输出清单，便于其他程序读取。

以下是从仓库根目录运行的实际输出。示例只生成清单，未执行其中的检查或测试。

```console
$ python3 -I -B -S examples_local/ex05_compose.py
{
  "script": "verify",
  "commands": [
    "ruff check src",
    "ruff format --check src",
    "python -m unittest -v test_local"
  ]
}
```

## 示例 06 · 按矩阵条件追加或替换依赖

[`ex06_options.py`](examples_local/ex06_options.py) 用本地 Hatch 的 [`apply_overrides()`](src/hatch/project/env.py) 对比两种[环境配置覆盖方式](docs/config/environment/advanced.md#overwriting)。假设基础依赖是 `["pytest"]`，只在并行测试时加入 `pytest-xdist`，可以这样配置。

```toml
[tool.hatch.envs.test]
dependencies = ["pytest"]

[[tool.hatch.envs.test.matrix]]
mode = ["serial", "parallel"]

[tool.hatch.envs.test.overrides]
matrix.mode.dependencies = [{ value = "pytest-xdist", if = ["parallel"] }]
```

把 `dependencies` 改成 `set-dependencies` 后，Hatch 会用符合 `if` 条件的条目替换整个依赖列表。**串行模式下没有条目匹配，列表会被清空。** 若两个模式都需要保留原有的 `pytest`，应使用默认的追加方式。

以下是从仓库根目录运行的实际输出。四种组合都在内存中计算，未安装依赖。

```console
$ python3 -I -B -S examples_local/ex06_options.py
dependencies
  serial -> ['pytest']
  parallel -> ['pytest', 'pytest-xdist']
set-dependencies
  serial -> []
  parallel -> ['pytest-xdist']
```

## 内部实现

以示例 02 的测试矩阵为例，假设 `test` 有三个 Python 版本和两种测试套件。要理解 `hatch run +py=3.11,3.12 -suite=integration test:pytest` 如何选出两个环境，可以沿着配置、筛选、执行三个阶段阅读源码。

### 项目定位与配置缓存

[`Project`](src/hatch/project/core.py#L22) 保存起始路径，首次访问 `root` 时逐级向父目录查找 `pyproject.toml` 或 `setup.py`。`_root` 保存结果，`_root_searched` 标记是否已经查找过。即使结果是 `None`，再次访问也能跳过目录遍历。

`raw_config` 保存原始配置字典。[`ProjectMetadata.hatch`](backend/src/hatchling/metadata/core.py#L304) 读取 `[tool.hatch]`，再用 `hatch.toml` 的内容调用 `dict.update()`。这一步按顶层键覆盖，例如两处都有 `envs` 时，后者替换整个 `envs` 表。随后 `Project.config` 用合并结果创建并缓存 `ProjectConfig`。

### 从环境模板生成矩阵

[`ProjectConfig.envs`](src/hatch/project/config.py#L167) 首次求值时，先收集插件提供的初始环境，再按环境名合并用户配置。[`_populate_default_env_values()`](src/hatch/project/config.py#L734) 递归处理模板继承。集合 `seen` 记录已完成的环境，列表 `active` 记录当前继承路径，遇到循环时可据此报告完整路径。子环境保留自己的设置，缺失的脚本按名称补齐，父环境的 `matrix` 不参与继承。

每个矩阵块把 Python 维度排在最前，用 `itertools.product()` 枚举各维度的笛卡尔积，再用 `zip()` 把每个组合还原成变量字典。每个组合都有一份深拷贝的基础配置，修改其中的依赖列表不会影响其他组合。展开后，三个字典分别支持不同的查询。

| 查询 | 数据结构 | 示例结果 |
| --- | --- | --- |
| 某个矩阵包含哪些环境 | `matrices["test"]["envs"]` | 以六个具体环境名为键，值为各自的变量字典 |
| 某个环境对应哪些变量 | `matrix_variables["test.py3.12-unit"]` | `{"python": "3.12", "suite": "unit"}` |
| 创建环境时用什么配置 | `envs["test.py3.12-unit"]` | 包含环境类型、Python 版本及适用覆盖项的配置字典 |

[`apply_overrides()`](src/hatch/project/env.py#L39) 按选项类型选择处理函数。对矩阵环境，依次处理平台、环境变量、矩阵变量和名称匹配规则。示例 06 的关键在于[列表处理函数](src/hatch/project/env.py#L136)先按 `if` 筛出新条目，再决定如何写回。普通 `dependencies` 向原列表追加，`set-dependencies` 直接赋值，所以没有匹配项时也会写入 `[]`。

### 六个候选环境如何筛成两个

[`hatch run`](src/hatch/cli/run/__init__.py#L130) 将开头的 `+`、`-` 参数分别收集为包含和排除条件，把 `test:pytest` 拆成环境名和命令，交给 [`env run`](src/hatch/cli/env/run.py#L80)。[`parse_matrix_variables()`](src/hatch/utils/runner.py#L35) 将 `py` 统一为 `python`，用集合保存逗号分隔的可选值。重复的值会去重，重复指定同一个变量则抛出 `ValueError`。

| 阶段 | 判定规则 | 剩余环境数 |
| --- | --- | --- |
| 展开矩阵 | 3 个 Python 版本 × 2 个套件 | 6 |
| 检查排除条件 | 命中任一排除条件就跳过，此处排除 `integration` | 3 |
| 检查包含条件 | 所有包含条件都要满足，此处接受 Python 3.11 或 3.12 | 2 |

[`select_environments()`](src/hatch/utils/runner.py#L50) 实际只遍历一次候选字典，对每个环境先检查排除条件，再检查包含条件，按原顺序返回 `test.py3.11-unit` 和 `test.py3.12-unit`。若有 N 个环境、K 个筛选变量，每个环境最多检查 K 个条件。筛选发生在矩阵展开后，因此即使只选中一个环境，也已生成所有组合的配置。

### 脚本引用与命令执行

示例 05 使用的 [`ProjectConfig.scripts`](src/hatch/project/config.py#L489) 先把单条命令和命令数组统一成 `dict[str, list[str]]`。[`expand_script_commands()`](src/hatch/project/config.py#L691) 深度优先展开脚本引用。`active` 保存当前调用链，用于检测 `check → lint → check` 这样的循环。`seen` 在这里是字典，缓存每个脚本已经展开的命令列表。

例如 `verify` 引用 `style` 和 `test -v test_local`。展开 `test` 时缓存的是 `python -m unittest`，随后 [`format_script_commands()`](src/hatch/project/utils.py#L20) 才给本次引用追加参数。因此下次引用 `test` 时不会带上上次的参数。

[`Application.runner_context()`](src/hatch/cli/application.py#L106) 是生成器。每轮先交出一个 `ExecutionContext`，让命令行处理函数填入命令列表、环境变量和错误处理选项。恢复迭代后，Hatch 准备环境，再由 [`EnvironmentInterface.resolve_commands()`](src/hatch/env/plugin/interface.py#L1000) 展开环境脚本、填入上下文参数，最后逐条执行。

### 依赖展开与同步

[`hatch.utils.dep`](src/hatch/utils/dep.py#L61) 对两类依赖引用采用不同的遍历方法。

- **依赖组**通过 `get_complex_dependency_group()` 递归展开 `include-group`。`past_groups` 元组记录当前路径，检测到循环时抛出 `ValueError`，找不到组时抛出 `LookupError`。
- **本地项目的可选依赖**通过 `resolve_extras()` 广度优先展开。它用 `deque` 保存待处理的依赖字符串，用 `seen` 集合避免重复处理。本地项目引用的可选依赖进入队尾，外部依赖进入结果列表。

[`Project.prepare_environment()`](src/hatch/project/core.py#L197) 在环境不存在时先创建环境，并按配置安装项目。默认的 [`hash_dependencies()`](src/hatch/utils/dep.py#L25) 将依赖规范化、去重、去空格、排序并拼接，再计算 SHA-256 摘要。[`EnvironmentMetadata`](src/hatch/project/env.py#L413) 用 JSON 保存上次的摘要。摘要变化时，Hatch 才检查已安装依赖是否满足要求，按需同步并更新记录。对于已启用锁定且有依赖输入的环境，锁文件缺失也会触发重新生成。

### 插件查找与构建

[`Project.get_environment()`](src/hatch/project/core.py#L141) 从配置取出 `type`，按名称查找环境插件类。Hatch 的 [`PluginManager`](src/hatch/plugin/manager.py) 继承自 [Hatchling 的实现](backend/src/hatchling/plugin/manager.py)。第一次访问某类插件时，管理器创建并缓存 `ClassRegister`。它将注册钩子返回的类按 `PLUGIN_NAME` 组织成字典，拒绝空名和重名。第三方插件尚未加载时，按名称查找会先尝试内置插件。

[`hatch build`](src/hatch/cli/build/__init__.py#L134) 先准备构建环境。选用 Hatchling 时，它在该环境中调用 `python -m hatchling build`。[`BuilderInterface.build()`](backend/src/hatchling/builders/plugin/interface.py#L90) 用 `get_version_api()` 返回的字典选择构建方法，例如 wheel 的 `standard` 和 `editable`。每次构建使用独立的 `build_data` 字典，依次运行初始化钩子、构建方法和收尾钩子，最后用 `yield` 返回产物路径。

## 示例 07 · 中文脚本名与 Unicode 路径

[`ex07_unicode.py`](examples_local/ex07_unicode.py) 在内存中的 TOML 配置里用双引号包住中文键名。脚本 `检查全部` 两次引用 `检查文档`，分别传入含中文、空格和重音字母的示例路径。

[`ProjectConfig.scripts`](src/hatch/project/config.py#L489) 展开引用时保留了路径原有的双引号。示例用 `shlex.split()` 按 POSIX 规则拆分命令，断言每个路径都是一个完整参数，字符与原文一致。这里只预览命令，未读取示例文档或执行 `doctest`。

在仓库根目录运行的命令和实际输出如下。

```console
$ python3 -I -B -S examples_local/ex07_unicode.py
检查全部
python -m doctest "文档/快速入门 第一章.txt"
python -m doctest "文档/Café 示例.txt"
```
