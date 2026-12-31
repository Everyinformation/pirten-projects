# tox 学习笔记 · 1/17

## tox 解决什么问题

同一个 Python 包换了 Python 版本、解释器实现或依赖组合后，还能否构建、安装并通过测试？按 [README](README.md) 的定位，tox 把这些检查写进一份项目配置，让本地和持续集成（CI）共用同一套流程。tox 管理环境、调度命令并汇总结果，具体测试交给项目选用的工具（如 pytest）。

以本项目的 [tox.toml](tox.toml) 为例，`env_list` 同时列出多个 Python 版本和 `type` 等任务。`[env_run_base]` 定义通用设置，`[env.type]` 指定 Python 3.15 和类型检查工具。想知道这个环境最终执行什么，可用 `tox config -e type -k commands` 查看。配置中依次列出 `ty`、`mypy` 和 `pyrefly`。

## 命令行接口

`tox` 和 `python -m tox` 都进入 [tox.run.run](src/tox/run.py)。以下是 [内置子命令](src/tox/session/cmd/) 及其别名。

| 子命令 | 别名 | 用途 |
| --- | --- | --- |
| `config` | `c` | 显示生效配置。用 `--core` 包含全局项，`-k` 筛选键，`--format` 选择 INI（默认）、JSON 或 TOML |
| `list` | `l` | 列出默认及其他运行环境，`-d` 仅列默认环境 |
| `depends` | `de` | 查看环境依赖和执行顺序 |
| `run` | `r` | 顺序运行选中的环境 |
| `run-parallel` | `p` | 按依赖关系并行运行环境 |
| `exec` | `e` | 在单个环境中执行 `--` 后给出的临时命令 |
| `devenv` | `d` | 按指定环境的配置创建开发环境 |
| `quickstart` | `q` | 生成起始配置 `tox.ini` |
| `schema` | — | 输出 TOML 配置的 JSON Schema |
| `man` | — | 帮助设置 tox 手册页 |
| `legacy` | `le` | 兼容旧式选项。省略子命令时走此入口，通常转到顺序运行 |

`tox run` 默认选取 `env_list`，也可用 `-e` 指定环境、`-m` 选标签或 `-f` 选因子。配置项 `depends` 只约束已选环境的执行顺序，不会自动选中其依赖。常规运行会创建或复用虚拟环境，按配置安装依赖和项目，执行 `commands_pre`、`commands`、`commands_post`，最后汇总退出码。`--result-json` 可保存运行记录。

## Python 入口

[顶层包](src/tox/__init__.py) 的 `__all__` 只包含 `main` 和 `__version__`。下表也列出启动流程用到的子模块入口。后文按本地 [插件 API 参考](docs/plugin/api.rst) 和 [钩子规范](src/tox/plugin/spec.py) 整理，并补充常用的模块导出。

| 入口 | 用途 |
| --- | --- |
| `tox.main(args: Sequence[str]) -> int` | 即 `tox.run.main`。传入不含程序名的参数序列，正常完成时返回退出码 |
| `tox.__version__` | 版本字符串，来自构建时生成的 `tox.version` |
| `tox.run.run(args=None)` | 默认读取 `sys.argv[1:]`，用 `SystemExit` 结束进程 |
| `tox.run.setup_state(args) -> State` | 解析参数并构造会话状态，尚未分派子命令 |
| `tox.provision.provision(state)` | 检查运行 tox 自身所需的 `requires` 和 `min_version`。满足时返回 `False`，否则可在专用环境中重启 tox |

## 配置 API

`tox config` 用来查看生效配置。Python 端的配置类是 [tox.config.main.Config](src/tox/config/main.py)，插件通常通过 `state.conf` 取得它。以本项目为例，`state.conf.core["env_list"]` 给出默认环境列表，`state.envs["type"].conf["commands"]` 给出该环境的命令列表。

**项目配置的查找顺序**见 [discover.py](src/tox/config/source/discover.py)。未传 `-c/--conf` 时，从当前目录逐级向上，每层依次尝试 `tox.ini`、`setup.cfg` 的 `[tox:tox]`、`pyproject.toml` 的 `[tool.tox]`（先原生 TOML，再尝试 `legacy_tox_ini`）和 `tox.toml`，选首个可用来源。全程未找到时按空的 `tox.ini` 处理。

| 层次 | `tox.ini` | `tox.toml` | 常用键 |
| --- | --- | --- | --- |
| 全局 | `[tox]` | 文件顶层 | `env_list`、`requires`、`work_dir` |
| 运行环境默认值 | `[testenv]` | `[env_run_base]` | `base_python`、`deps`、`package`、`commands` |
| 单个环境 | `[testenv:type]` | `[env.type]` | `depends`、`set_env`、`pass_env`，也可覆盖默认值 |
| 打包环境默认值 | `[pkgenv]` | `[env_pkg_base]` | `package_root`、`deps` |

在 `pyproject.toml` 中，全局项放在 `[tool.tox]` 下，环境表写作 `[tool.tox.env.type]` 等。读取动态配置时，加载器先查当前环境，再查 `base` 指定的基础配置节。它会处理替换、类型转换和命令行覆盖。未设值时使用注册的默认值，结果通常会缓存。`-x/--override` 支持用 `=` 覆盖，部分类型也支持用 `+=` 追加。

| 模块（相对 `tox.config`） | 接口与职责 |
| --- | --- |
| `cli.parse`、`cli.parser` | `get_options(*args) -> Options` 汇集解析结果 `Parsed`、`--` 后的参数、配置源、命令处理器和日志处理器。`ToxParser` 继承 `ArgumentParserWithEnvAndConfig`，可用 `add_argument()`、`add_command()` 扩展 |
| `main` | `Config.core` 取全局配置，`get_env(name)` 取环境配置，`sections()`、`get_section_config()` 访问配置节，`pos_args(None)` 取原始透传参数 |
| [sets](src/tox/config/sets.py) | `ConfigSet` 的两个子类为 `CoreConfigSet`、`EnvConfigSet`。用 `add_config()`、`add_constant()` 注册，用 `[key]`、`load()` 读取，`get(key, type)` 检查类型，`get_optional()` 还允许值为 `None` |
| `of_type` | `ConfigDefinition`、`ConfigConstantDefinition`、`ConfigDynamicDefinition` 描述键、别名及常量或动态值 |
| `source`、`source.api` | `discover_source()`、`find_source_in_directory()` 查找配置源。`Source` 提供配置节与加载器，`FactorLabelSource` 提供因子标签 |
| `loader.section`、`loader.api` | `Section` 标识配置节。`Loader` 加载值，`ConfigLoadArgs` 跟踪引用链，`Override` 表示覆盖项 |
| `loader.ini`、`loader.toml`、`loader.memory` | `IniLoader`、`TomlLoader`、`MemoryLoader` 分别从 INI、TOML 和内存取值 |
| `loader.convert`、`loader.replacer` | `Convert`、`Factory` 负责类型转换与构造，`MatchExpression`、`MatchError`、`LoadedText` 用于表达式替换 |
| `types` | `EnvList` 表示有序去重的环境名，`FactorGroup` 表示因子组，`Command` 表示一条命令及其退出码处理规则 |
| `set_env` | `SetEnv` 管理环境变量，配套类型有 `SetEnvEntry`、`SetEnvReference`、`SetEnvLines`、`Replacer` |

## 插件接口

tox 用 pluggy 发现插件。可在项目配置文件同目录的 `toxfile.py` 中实现插件，或通过 `[project.entry-points.tox]` 声明插件入口。`tox.plugin.NAME` 为 `"tox"`，`tox.plugin.impl` 是标记以下九个钩子实现的装饰器。

| `tox.plugin.spec` 钩子 | 用途 |
| --- | --- |
| `tox_add_option(parser)` | 增加选项或子命令 |
| `tox_add_core_config(core_conf, state)` | 注册全局配置项 |
| `tox_add_env_config(env_conf, state)` | 为各环境注册配置项 |
| `tox_register_tox_env(register)` | 注册运行或打包环境类型 |
| `tox_extend_envs() -> Iterable[str]` | 提供额外环境名，可配合 `state.conf.memory_seed_loaders` 注入配置 |
| `tox_on_install(tox_env, arguments, section, of_type)` | 在安装前查看安装参数及其来源 |
| `tox_before_run_commands(tox_env)` | 在整组命令开始前调用 |
| `tox_after_run_commands(tox_env, exit_code, outcomes)` | 在整组命令结束后接收退出码和各次执行结果 |
| `tox_env_teardown(tox_env)` | 在环境收尾后调用 |

`tox_append_version_info() -> str` 可为 `--version` 补充信息。tox 按函数名查找它，无需 `@impl`。

## 会话、环境与执行 API

| 模块（相对 `tox`） | 接口与职责 |
| --- | --- |
| `session.state`、`session.env_select` | `State` 持有配置和日志处理器。`CliEnv` 表示环境选择，`state.envs` 是 `EnvSelector`。其 `iter()` 默认给出已选运行环境名，`state.envs[name]` 取环境对象 |
| `tox_env.register` | `ToxEnvRegister` 与实例 `REGISTER`。用 `add_run_env()`、`add_package_env()` 注册，用 `runner()`、`package()` 查询 |
| `tox_env.api`、`tox_env.info` | `ToxEnvCreateArgs` 提供构造参数。`ToxEnv` 提供 `setup()`、`execute()`、`execute_async()`、`interrupt()`、`teardown()`。`Info` 缓存环境状态 |
| `tox_env.runner`、`tox_env.package` | `RunToxEnv` 运行命令，`PackageToxEnv.perform_packaging()` 生成供安装的 `Package` |
| `tox_env.installer` | `Installer.install()` 执行安装，`installed()` 列出已装包。`InstallArguments` 描述内置安装参数类型 |
| `tox_env.python` 下的 `pip.req.file`、`pip.req_file`、`pylock` | `EnvironmentProvider`、`RequirementsFile` 处理依赖文件，`PythonDeps` 表示 `deps`，`Pylock` 读取锁文件 |
| `execute` | 导出 `ExecuteRequest` 和 `Outcome`。前者描述命令、目录、环境及输入，后者包含 `exit_code`、`out`、`err`、`elapsed` 等结果 |
| `execute.request`、`execute.api`、`execute.stream` | `StdinSource` 选择输入源。`Execute`、`ExecuteOptions`、`ExecuteInstance` 定义执行方式，`ExecuteStatus`、`FinishedExecuteStatus` 表示状态，`SyncWrite` 同步输出 |
| `journal`、`report` | `Journal`、`EnvJournal`、`write_journal()` 记录并保存结果。`ToxHandler` 管理日志，`HandledError` 表示已处理的错误 |
| `tox_env.errors` | `Recreate`、`Skip`、`Fail`、`RunnerUnavailable` 分别表示需重建、跳过、失败、运行器不可用 |
| `pytest` | `tox_project` 夹具提供 `ToxProjectCreator` 来创建测试项目。`ToxProject.run()` 返回 `ToxRunOutcome`，可断言退出状态和输出 |

## 第 2/17 步 · 读取环境和命令

[ex01_basic.py](examples_local/ex01_basic.py) 用标准库 `tomllib` 读取本项目的 `tox.toml`，再用 `EnvList` 按声明顺序列出默认环境，用 `Command.shell` 把 `[env.type]` 中的参数列表转成可读的命令行。示例只显示文件中直接声明的值，不执行这些命令。

本地缺少构建时生成的 `src/tox/version.py` 和 `virtualenv` 等依赖。示例跳过 `tox` 与 `tox.execute` 的包初始化，从当前项目的 `src/tox/config/types.py` 加载上述两个类型，无需启动完整 CLI。

在项目根目录运行 `python3 -I -B examples_local/ex01_basic.py`，退出码为 `0`。实际标准输出如下。

```text
默认环境 3.15, 3.14, 3.13, 3.12, 3.11, 3.14t, 3.15t, cov, docs, fix, pkg_meta, type, type-min
type 环境的命令
  ty check --python-platform all --output-format concise --error-on-warning .
  mypy
  pyrefly check
```

## 第 3/17 步 · 从配置命令构造执行请求

[ex02_more.py](examples_local/ex02_more.py) 沿用上一步的本地加载方式，将 [Command](src/tox/config/types.py) 的 `args` 传给 [ExecuteRequest](src/tox/execute/request.py)。示例只构造并预览请求，未启动 pytest。

- `Command` 把开头独立的 `-` 解析为 `ignore_exit_code=True`。`raw_args` 保留该前缀，传给执行器的 `args` 则从 `python` 开始。
- `-k` 后的 `fast or smoke` 是单个参数。`request.shell_cmd` 在本机用引号显示它，保留其中的空格。
- `stdin=StdinSource.OFF` 禁用标准输入，`capture=True` 要求捕获输出。`run_id` 标识这次请求。

在项目根目录运行 `python3 -I -B examples_local/ex02_more.py`，参数和标志位断言均通过，退出码为 `0`。实际标准输出如下。

```text
忽略非零退出码 = True
commands[0] = python -m pytest -k 'fast or smoke'
stdin = OFF, capture = True
```

## 第 4/17 步 · 空命令与特殊字符

[ex03_edge.py](examples_local/ex03_edge.py) 使用本地 [ExecuteRequest](src/tox/execute/request.py) 验证两种边界情况，只构造请求和预览命令。

- 传入 `cmd=[]` 时，构造函数抛出 `ValueError`。示例捕获并核对了异常消息。
- 在 `python -c` 后传入空字符串时，`request.cmd` 保留了该参数。中文、空格、单引号和 `&` 也都保留在各自的参数中。在本机用 `shlex.split(request.shell_cmd)` 重新解析预览文本，得到的列表与原始输入完全一致。Windows 的引号规则不同，示例在该平台跳过这项解析检查。

在项目根目录运行 `python3 -I -B examples_local/ex03_edge.py`，断言全部通过，退出码为 `0`。实际标准输出如下。

```text
空命令触发 ValueError('cannot execute an empty command')
参数列表 ['python', '-c', '', '分组 A', "a'b", 'a&b']
命令预览 python -c '' '分组 A' 'a'"'"'b' 'a&b'
```

## 第 5/17 步 · 离线比较两个环境的依赖

从构建文档切换到类型检查，需要额外准备哪些工具？[ex04_real.py](examples_local/ex04_real.py) 默认比较 `docs` 和 `type`，也可在命令后依次指定基准环境和目标环境。

脚本从本项目的 [tox.toml](tox.toml) 读取 `dependency_groups`，环境未单独声明时使用 `[env_run_base]` 的值。它用 `packaging.utils.canonicalize_name` 规范化组名，再调用本地 [dependency_groups.resolve](src/tox/tox_env/python/dependency_groups.py) 展开 [pyproject.toml](pyproject.toml) 中的 `include-group`。比较范围限于去重后的依赖组声明，包含版本约束，不查询已安装的软件包，也不安装依赖。

在项目根目录运行 `python3 -I -B examples_local/ex04_real.py`，退出码为 `0`。实际标准输出如下。

```text
docs → type
依赖声明共 40 → 45 条，两边共有 40 条
新增 5 条
  mypy>=2.3
  pyrefly>=1.2
  ty>=0.0.100
  types-colorama>=0.4.15
  types-docutils>=0.21
移除 0 条
```

`type` 组包含 `docs` 和 `test` 两组，因此覆盖了 `docs` 环境的全部 40 条声明。反向比较 `type docs` 时仅移除上述 5 条。另验证了 `3.12 fast` 的 26 条声明完全相同，以及输入未知环境名时脚本给出可选环境并以退出码 `2` 结束。

## 第 9/17 步 · 用标准库和 tox 生成 JSON 执行计划

[ex05_compose.py](examples_local/ex05_compose.py) 模拟 CI 中先测试多个 Python 版本、再汇总报告的场景。示例只预览顺序，不创建环境或运行测试命令。

1. 标准库 `configparser` 读取内嵌的简化 INI 配置。tox 的 `EnvList` 按首次出现的顺序去重，`Section` 生成各环境的配置节名。
2. `fnmatch.fnmatchcase` 在已选环境中匹配 `report` 的依赖模式 `py3*`。本地 tox 的 [stable_topological_sort](src/tox/util/graph.py) 将依赖排在前面。
3. `json.dumps` 输出去重后的环境列表 `selected` 和执行顺序 `order`。两个 Python 环境都可先运行，因此保留声明顺序，`report` 排到最后。

在项目根目录运行 `python3 -I -B examples_local/ex05_compose.py`，退出码为 `0`。实际标准输出如下。

```json
{
  "selected": [
    "report",
    "py312",
    "py311"
  ],
  "order": [
    "py312",
    "py311",
    "report"
  ]
}
```

## 第 10/17 步 · 命令前缀与日志显示选项

[ex06_options.py](examples_local/ex06_options.py) 用虚构的测试名 `demo_case` 演示两个关键字参数。示例只解析命令并预览请求，未启动 pytest。

- [Command](src/tox/config/types.py) 默认把首个独立的 `-` 解释为忽略非零退出码的标记。传入 `parse_dash=False` 后，`-` 保留在参数列表首位。该选项只影响 `-`，首个独立的 `!` 仍会设置 `invert_exit_code=True`，表示预期命令以非零状态退出。
- [ExecuteRequest](src/tox/execute/request.py) 的 `redactors=(mask_case,)` 指定自定义遮盖函数。函数逐个处理参数，返回等长字符串。`shell_cmd_redacted` 中的测试名显示为星号，原始 `request.cmd` 保持不变。

在项目根目录运行 `python3 -I -B examples_local/ex06_options.py`，断言全部通过，退出码为 `0`。实际标准输出如下。

```text
前缀 -（默认） pytest -k demo_case  ignore_exit_code=True
前缀 -（parse_dash=False） - pytest -k demo_case  ignore_exit_code=False
前缀 !（parse_dash=False） pytest -k demo_case  invert_exit_code=True
日志预览 pytest -k '*********'
```
