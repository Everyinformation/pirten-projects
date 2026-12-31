# virtualenv 源码笔记

## 解决什么问题

两个项目需要同一个包的不同版本时，共用一套安装目录会让一次升级影响另一个项目。
[virtualenv](README.md) 基于已有的 Python 解释器，为每个项目创建独立的环境目录。
每个环境都有自己的 Python 入口、脚本目录和 `site-packages`，默认不加载系统的第三方包。
如需共享系统包，可用 `--system-site-packages`。

创建环境时会生成激活脚本，但不会自动切换当前终端。激活脚本主要把环境的脚本目录放到
`PATH` 最前面。直接指定环境内的 Python 路径也能使用该环境。

## 顶层 Python API

按 [包入口的 `__all__`](src/virtualenv/__init__.py)，`virtualenv` 公开以下三个名称。
两个函数都在 [`run/__init__.py`](src/virtualenv/run/__init__.py) 中实现。

| 接口 | 用途 |
| --- | --- |
| `virtualenv.cli_run(args, options=None, setup_logging=True, env=None) -> Session` | 准备会话，调用 `Session.run()` 创建环境，退出上下文后返回该会话。 |
| `virtualenv.session_via_cli(args, options=None, setup_logging=True, env=None) -> Session` | 解析参数、查找解释器并选择组件，返回尚未执行的会话。可据此查看目标路径和配置。 |
| `virtualenv.__version__` | virtualenv 包的版本字符串，来自构建时生成的 `version.py`。 |

两个函数的参数相同。

- `args` 是不含程序名的字符串序列。每个参数单独占一项，例如 `["-p", "python3.12", ".venv"]`，
  其中 `-p` 指定基础解释器，`.venv` 是目标目录。
- `options` 可传入 `virtualenv.config.cli.parser.VirtualEnvOptions` 实例，解析器会将结果写入该对象。
  `get_source(key)` 可查选项来源，通常按命令行、`VIRTUALENV_*` 环境变量、`virtualenv.ini`、内置默认值的顺序取值。
- `setup_logging=False` 保留调用方已有的日志处理器。默认值 `True` 会配置根日志记录器。
- `env` 是环境变量名到字符串值的映射，传入 `None` 时使用 `os.environ`。

`session_via_cli` **不会创建目标环境**，但准备会话时可能读写应用缓存。
`--upgrade-embed-wheels` 会在参数处理阶段触发更新，可能联网并以 `SystemExit` 退出。
执行创建时，安装初始包也可能触发下载或后台更新。

## 会话与执行流程

命令行入口 `virtualenv` 和 `python -m virtualenv` 都经由
[`__main__.py`](src/virtualenv/__main__.py) 的 `run_with_catch()` 和 `run()` 调用 `cli_run`。

[virtualenv.run.session.Session](src/virtualenv/run/session.py) 提供 `interpreter`、`creator`、
`seeder`、`activators` 和 `verbosity` 属性。可通过 `session.creator.dest` 查看环境目录，
通过 `session.creator.exe` 查看环境内的解释器路径。函数文档将会话结构标为实验性接口。

`Session.run()` 依次创建目录和解释器入口、按配置安装初始包、生成激活脚本，最后写入 `pyvenv.cfg`。
`--no-seed` 可跳过初始包安装。手动管理会话时可用 `with`，退出时会关闭应用数据存储。

## 插件扩展接口

[pyproject.toml](pyproject.toml) 注册了四组[插件入口](docs/plugin/api.rst)。

| 入口组 | 基类 | 主要职责 |
| --- | --- | --- |
| `virtualenv.discovery` | `virtualenv.discovery.discover.Discover` | `run()` 查找解释器，返回 `PythonInfo` 或 `None`。 |
| `virtualenv.create` | `virtualenv.create.creator.Creator` | `can_create()` 判断是否支持目标解释器，`create()` 构建环境。 |
| `virtualenv.seed` | `virtualenv.seed.seeder.Seeder` | `run(creator)` 安装 pip 等初始包。 |
| `virtualenv.activate` | `virtualenv.activation.activator.Activator` | `generate(creator)` 生成激活脚本并返回文件路径列表。 |

## 示例 01：预览环境参数

[`examples_local/ex01_basic.py`](examples_local/ex01_basic.py) 用 `--no-seed` 指定跳过初始包安装。
依赖齐全时，示例通过 `session_via_cli` 查看会话，不调用 `Session.run()`。

本次从项目根目录运行。由于缺少 `filelock`，顶层导入失败，未执行会话预览。
示例改用本地源码中的 `VirtualEnvConfigParser`，仅注册并解析 `--no-seed` 和目标目录两个参数。
`cli` 表示该选项来自传入的命令行参数。

```console
$ env -i PATH=/usr/bin:/bin LANG=C.UTF-8 python3 -I -B examples_local/ex01_basic.py
缺少 filelock，仅演示参数解析。
目标目录名 demo
跳过初始包安装 True
no_seed 参数来源 cli
目标目录已创建 False
```

## 示例 02：组合指定 Python 解释器和日志详细程度

[`examples_local/ex02_more.py`](examples_local/ex02_more.py) 把同一个 `VirtualEnvOptions` 对象传给
[`VirtualEnvConfigParser`](src/virtualenv/config/cli/parser.py)，比较三次解析结果。
由于本地缺少 `filelock`，示例直接加载配置子模块，按源码注册 `-p`、`-v` 和 `-q`。
这里只解析候选条件，不查找解释器或创建环境。

- 未传 `-p` 时，示例从自定义的 `VIRTUALENV_PYTHON` 读取版本范围。`>=3.11,<3.13` 是一个候选条件。
- 连用 `-p` 和 `--python` 时，`ExtendAction` 按输入顺序收集两个候选，覆盖环境变量的值。
  `options.get_source("python")` 从 `env var` 变为 `cli`。
- 第三次解析省略 `-p`，候选条件恢复为环境变量的值。`options.verbosity` 从默认值 2 重新计算，
  `-vv` 将它提高到 4，`-qqq` 将它降至下限 0。

三组断言均通过，实际输出如下。

```console
$ env -i PATH=/usr/bin:/bin LANG=C.UTF-8 python3 -I -B examples_local/ex02_more.py
参数 []
  解释器候选 ['>=3.11,<3.13'] 来源 env var
  日志详细程度 2
参数 ['-p', 'python3.13', '--python', 'python3.12', '-vv']
  解释器候选 ['python3.13', 'python3.12'] 来源 cli
  日志详细程度 4
参数 ['-qqq']
  解释器候选 ['>=3.11,<3.13'] 来源 env var
  日志详细程度 0
```

## 示例 03：pyvenv.cfg 的边界情况

[`examples_local/ex03_edge.py`](examples_local/ex03_edge.py) 直接加载本地源码中的
[`PyEnvCfg`](src/virtualenv/create/pyenv_cfg.py)，调用 `serialize()` 在内存中生成 UTF-8 字节串。
示例不调用 `write()`，不会写入配置文件或创建虚拟环境。

- 空配置返回空字节串 `b''`。
- `prompt` 中的中文和等号会保留，换行符会替换为空格。输出中末尾的 `\n` 是配置行的结束符。
- `home` 中的换行符会导致 `ValueError`，因为替换字符会改变路径。
- 当配置指定 CPython 3.11 或更高版本时，整个配置的 UTF-8 编码必须小于 32 KiB。
  示例指定 3.11，验证了 32,767 字节可以序列化，再增加一个 ASCII 字符就会触发 `ValueError`。

五个用例均通过，示例捕获并核对了两次预期异常。实际输出如下。

```console
$ env -i PATH=/usr/bin:/bin LANG=C.UTF-8 python3 -I -B examples_local/ex03_edge.py
空配置 b''
含换行的提示符 'prompt = "项目 测试 = A"\n'
含换行的 home ValueError cannot record home path 'demo\npython' in pyvenv.cfg
32767 字节，序列化成功
32768 字节 ValueError pyvenv.cfg must be smaller than 32 KiB for CPython to start
```

## 示例 04：在 CI 测试前检查虚拟环境配置

[`examples_local/ex04_real.py`](examples_local/ex04_real.py) 模拟一个要求使用 Python 3.12、
禁用系统第三方包的项目。这两项是示例项目的约定。脚本直接调用本地源码的
[`PyEnvCfg.from_folder()`](src/virtualenv/create/pyenv_cfg.py) 读取 `pyvenv.cfg`，
优先取 `python-version`，缺少时依次尝试 `version_info` 和 `version`，只比较主、次版本号。
它还检查 `include-system-site-packages` 是否明确设为 `false`。

无参数运行时，脚本在临时目录中生成三组虚构样本，运行后自动清理。实际输出如下。

```console
$ env -i PATH=/usr/bin:/bin LANG=C.UTF-8 python3 -I -B examples_local/ex04_real.py
[通过] web  Python 3.12，系统第三方包已禁用
[未通过] worker  需要 Python 3.12，配置为 3.11，启用了系统第三方包
[未通过] docs  找不到 pyvenv.cfg
```

`worker` 和 `docs` 是故意设置的反例。三组结果均符合预期，演示退出码为 `0`。
在脚本名后传入一个环境目录时，脚本只读该目录的配置，通过返回 `0`，不通过返回 `1`。
另用八组临时样本验证了该模式的退出码和诊断信息，原始样本均未改变。
检查范围仅限配置文件，无法确认解释器能否启动或实际加载了哪些包。

## 示例 05：合并配置并导出 JSON 报告

[`examples_local/ex05_compose.py`](examples_local/ex05_compose.py) 用 `configparser` 在
`tempfile.TemporaryDirectory` 中写入一份示例 `virtualenv.ini`，用 `shlex.split()` 拆分带引号的参数。
本地源码的 [`VirtualEnvConfigParser`](src/virtualenv/config/cli/parser.py) 解析三项配置，
再由 `json.dumps()` 输出生效值和 `get_source()` 返回的来源。
示例只使用自定义的环境变量映射，不查找解释器或创建虚拟环境。

- `python` 保留 INI 文件中两行候选解释器的顺序。
- `VIRTUALENV_NO_SEED=yes` 覆盖文件中的 `no_seed = no`，得到布尔值 `true`。
- `--prompt "离线 测试"` 覆盖环境变量中的 `CI` 和文件中的 `项目默认`，引号内的空格得以保留。

在项目根目录运行 `env -i PATH=/usr/bin:/bin LANG=C.UTF-8 python3 -I -B examples_local/ex05_compose.py`，实际输出如下。

```json
{
  "python": {
    "value": [
      "python3.12",
      "python3.11"
    ],
    "source": "file"
  },
  "no_seed": {
    "value": true,
    "source": "env var"
  },
  "prompt": {
    "value": "离线 测试",
    "source": "cli"
  }
}
```

## 示例 06：控制 .venv 和 .gitignore 的生成

[`examples_local/ex06_options.py`](examples_local/ex06_options.py) 比较五个独立的临时目录。
项目目录含有 `pyproject.toml`，普通目录没有。目标目录都叫 `demo`，开始时都没有 `.venv`。

- 默认情况下，只有项目目录会生成 `.venv` 文本文件，内容是目标目录名 `demo`。
- `--venv-redirect` 让普通目录也生成该文件。`--no-venv-redirect` 让项目目录跳过生成。
- `--no-vcs-ignore` 跳过生成 `demo/.gitignore`，不影响父目录中的 `.venv`。

示例使用本地 [`Creator`](src/virtualenv/create/creator.py) 的参数注册和文件生成逻辑。
子类的 `create()` 只建空目录，不安装解释器。源码树缺少构建生成的 `version.py`，
因此用 `0+demo` 填充内存中的版本字段，不写入 `pyvenv.cfg`。临时目录在每组演示后自动清理。

五组断言均通过。输出中的 `.venv` 表示文件指向的目录，`.gitignore` 表示文件是否存在。

```console
$ env -i PATH=/usr/bin:/bin LANG=C.UTF-8 python3 -I -B examples_local/ex06_options.py
普通目录  默认  .venv=无  .gitignore=True
项目目录  默认  .venv=demo  .gitignore=True
普通目录  --venv-redirect  .venv=demo  .gitignore=True
项目目录  --no-venv-redirect  .venv=无  .gitignore=True
项目目录  --no-vcs-ignore  .venv=demo  .gitignore=False
```
