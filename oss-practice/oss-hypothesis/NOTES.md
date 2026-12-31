# Hypothesis 学习笔记

本文依据仓库根目录 `README.md`、`hypothesis/README.md`、`hypothesis/src/hypothesis/` 下的源码，以及 `hypothesis/docs/` 中的快速入门和 API 参考整理。API 名称以当前检出的源码为准。

## 解决的问题

Hypothesis 是 Python 的属性测试库。使用者描述输入值的范围和需要满足的性质，Hypothesis 负责反复生成输入并调用测试函数。生成过程会覆盖普通值、边界值和容易遗漏的特殊情况，因此可以发现手写少量样例难以覆盖的 bug。

它的关键能力包括以下部分

- **策略驱动生成**。`hypothesis.strategies` 用组合式对象描述整数、文本、集合、日期时间、对象以及递归数据等输入空间。
- **自动收缩**。失败后，Conjecture 引擎会寻找仍能复现问题的更简单输入，报告最小失败样例，便于定位原因。
- **失败复现**。测试数据库会缓存失败样例，`seed` 和 `reproduce_failure` 可以重放特定搜索过程或失败输入。
- **过滤和搜索引导**。`assume`、策略的 `.filter()`，以及 `target()` 可以分别表达有效性约束和面向目标值的搜索。
- **状态序列测试**。`RuleBasedStateMachine` 让 Hypothesis 生成一系列相互依赖的操作，而不只是生成一次函数调用的参数。
- **测试框架集成**。装有 pytest 时会自动加载 Hypothesis pytest 插件，也可以和 unittest 一起使用。
- **可选扩展**。针对 NumPy、pandas、Django、Lark、时区、Redis 等依赖的策略和数据库适配器放在 `hypothesis.extra`，以减少核心库的必需依赖。

一个最小用法是

```python
from hypothesis import given, strategies as st

@given(st.lists(st.integers()))
def test_matches_builtin(values):
    assert sorted(values) == my_sort(values)
```

## 源码分层

- `hypothesis/core.py` 实现 `given`、`example`、`find`、种子和失败重放等测试执行入口。
- `hypothesis/strategies/` 暴露策略构造器，具体策略在 `_internal/` 中实现。
- `hypothesis/internal/conjecture/` 是生成、回放和收缩引擎，属于内部实现。
- `hypothesis/control.py` 提供测试体中的控制函数，例如 `assume`、`note`、`event`、`target`。
- `hypothesis/_settings.py` 管理运行设置、阶段、健康检查和输出详细程度。
- `hypothesis/database.py` 定义失败样例数据库及其本地、只读、多路复用等实现。
- `hypothesis/stateful.py` 实现规则状态机、Bundle 和规则装饰器。
- `hypothesis/observability.py` 暴露测试观测数据类型和文件投递函数。
- `hypothesis/extra/` 放置依赖可选包的集成，`hypothesis/lowlevel/` 放置面向高级用户的低级接口。

`hypothesis.internal`、`strategies._internal` 和以下划线开头的模块是实现细节，不应当作为普通用户 API 依赖。

## 顶层 `hypothesis` API

以下名称由 `hypothesis/__init__.py` 的 `__all__` 导出。

### 测试装饰器和搜索

- `given` 用策略装饰测试函数，自动运行多组输入并在失败时收缩。
- `example` 添加始终先运行的显式输入，支持 `.xfail()` 标记预期失败和 `.via()` 添加来源标签。
- `find` 在给定策略中搜索满足谓词的最小值。
- `seed` 为测试或状态机设置可复现的随机种子。
- `reproduce_failure` 根据 Hypothesis 版本和二进制 blob 重放失败输入。
- `infer` 是 `...` 的别名，可让 `given` 或 `strategies.builds` 依据类型标注推断策略。

### 测试体控制

- `assume(condition)` 放弃不满足条件的整个测试用例。
- `reject()` 在策略生成过程中拒绝当前用例。
- `note(value)` 为当前用例附加诊断信息。
- `event(value, payload="")` 记录可聚合的事件标签。
- `target(observation, label="")` 记录并引导搜索最大化数值观测。
- `currently_in_test_context()` 判断当前是否在 Hypothesis 测试上下文中。

### 设置、状态和辅助对象

- `settings` 是不可变配置对象，也可作为装饰器使用。主要参数有 `max_examples`、`derandomize`、`database`、`verbosity`、`phases`、`stateful_step_count`、`report_multiple_bugs`、`suppress_health_check`、`deadline`、`print_blob`、`backend` 和 `observability`。类方法包括 `register_profile`、`get_profile`、`load_profile` 和 `get_current_profile_name`。
- `Phase` 枚举测试阶段。
- `Verbosity` 枚举输出级别。
- `HealthCheck` 枚举健康检查项目，并提供 `HealthCheck.all()`。
- `ObservabilityConfig` 配置观测内容和回调。
- `register_random` 注册需要 Hypothesis 管理的随机源。
- `is_hypothesis_test` 判断对象是否为 Hypothesis 测试。
- `database`、`errors`、`strategies`、`stateful`、`provisional` 是公开子模块属性。
- `__version__` 和 `__version_info__` 提供版本信息。

## `hypothesis.strategies` 内置策略

策略是生成值的描述对象。策略对象继承 `SearchStrategy`，常用方法是 `.example()`、`.map()`、`.filter()` 和 `.flatmap()`。策略可以嵌套组合，也可以使用 `|` 作为 `one_of` 的简写。

### 基础值和数值

`none`、`nothing`、`just`、`booleans`、`integers`、`floats`、`complex_numbers`、`decimals`、`fractions`、`sampled_from`。

### 文本、字节和地址

`characters`、`text`、`binary`、`emails`、`from_regex`、`uuids`、`ip_addresses`、`slices`。

### 集合

`lists`、`tuples`、`sets`、`frozensets`、`iterables`、`dictionaries`、`fixed_dictionaries`、`permutations`。

### 日期时间和时区

`dates`、`times`、`datetimes`、`timedeltas`、`timezones`、`timezone_keys`。

### 组合、递归和依赖生成

`one_of`、`builds`、`composite`、`data`、`deferred`、`recursive`、`shared`、`functions`、`runner`。

### 类型和随机源

`from_type`、`register_type_strategy`、`randoms`、`random_module`。

### 策略相关类型

`SearchStrategy` 是策略基类，`DataObject` 是 `st.data()` 生成的交互式绘制对象，`DrawFn` 是 `@composite` 函数收到的 `draw` 类型。`composite` 可将多次 `draw()` 组合成自定义策略。

## 状态机 API

`hypothesis.stateful` 用于生成有状态的操作序列。

- `RuleBasedStateMachine` 是状态机基类，`TestCase` 属性可交给 unittest 或 pytest 运行。
- `rule` 将方法声明为可生成的操作，参数可以来自策略或 Bundle。
- `initialize` 声明测试开始时运行的初始化操作。
- `invariant` 声明每一步都应满足的不变量。
- `precondition` 根据机器当前状态启用或禁用规则。
- `Bundle` 保存规则产生、可被后续规则重用的值，支持 `.map()` 和 `.filter()`。
- `consumes(bundle)` 从 Bundle 取值并移除该值。
- `multiple(*values)` 将一次规则结果展开为多个 Bundle 值。
- `get_state_machine_test` 是把状态机类转换为测试类的较低层入口。
- `run_state_machine_as_test` 直接运行状态机而不依赖生成的 `TestCase` 类。

## 数据库 API

`hypothesis.database` 中的 `ExampleDatabase` 把字节键映射到字节值集合，主要用于缓存和重放失败样例。公开实现包括

- `InMemoryExampleDatabase`
- `DirectoryBasedExampleDatabase`
- `ReadOnlyDatabase`
- `MultiplexedDatabase`
- `GitHubArtifactDatabase`
- `BackgroundWriteDatabase`
- `ExampleDatabase` 抽象接口

`hypothesis.extra.redis.RedisExampleDatabase` 是 Redis 适配器。数据库是缓存机制，不能替代测试正确性保证，显式回归输入应使用 `@example`。

## 观测、低级和 provisional API

- `hypothesis.observability` 导出 `Observation`、`TestCaseObservation`、`InfoObservation`、`ObservationMetadata`、`PredicateCounts`、`ObservabilityConfig`、`deliver_to_file` 和 `observability_enabled`。观测通常用于 JSON Lines 输出、统计和外部分析。
- `hypothesis.lowlevel` 导出 `many` 和 `weighted_booleans`。它们允许精细控制集合大小或布尔值偏置，面向构建策略、工具和研究的高级用户，稳定性承诺弱于主 API。
- `hypothesis.provisional` 导出 `domains` 和 `urls`，另有 `get_top_level_domains`。该模块源码明确标注为 provisional，版本更新可能改变接口。

## Hypothesis 异常和警告

`hypothesis.errors` 中的非下划线异常和警告类型包括 `HypothesisException`、`UnsatisfiedAssumption`、`NoSuchExample`、`Unsatisfiable`、`ChoiceTooLarge`、`Flaky`、`FlakyReplay`、`FlakyStrategyDefinition`、`FlakyFailure`、`FlakyBackendFailure`、`InvalidArgument`、`ResolutionFailed`、`InvalidState`、`InvalidDefinition`、`HypothesisWarning`、`FailedHealthCheck`、`NonInteractiveExampleWarning`、`HypothesisDeprecationWarning`、`HypothesisSideeffectWarning`、`Frozen`、`DeadlineExceeded`、`StopTest`、`DidNotReproduce`、`Found`、`RewindRecursive`、`SmallSearchSpaceWarning`、`NonRoundTrippableCharactersWarning` 和 `BackendCannotProceed`。其中一部分是引擎控制流或内部重放使用的类型，普通测试通常只需要捕获 `InvalidArgument`、`Unsatisfiable`、`DeadlineExceeded`、`DidNotReproduce`、`Flaky` 及其子类。

## 可选 `hypothesis.extra` 集成

这些模块按需安装依赖，不属于核心安装的必需部分。

- **NumPy** `hypothesis.extra.numpy` 提供 `from_dtype`、`arrays`、`BroadcastableShapes`、`array_dtypes`、`nested_dtypes`、`scalar_dtypes`、`boolean_dtypes`、`integer_dtypes`、`unsigned_integer_dtypes`、`floating_dtypes`、`complex_number_dtypes`、`datetime64_dtypes`、`timedelta64_dtypes`、`byte_string_dtypes`、`unicode_string_dtypes`、`array_shapes`、`broadcastable_shapes`、`mutually_broadcastable_shapes`、`valid_tuple_axes`、`basic_indices` 和 `integer_array_indices`。
- **pandas** `hypothesis.extra.pandas` 提供 `range_indexes`、`indexes`、`series`、`column`、`columns` 和 `data_frames`。
- **Array API** `hypothesis.extra.array_api.make_strategies_namespace(xp, ...)` 根据一个 Array API 命名空间创建策略命名空间。生成的命名空间包括 `from_dtype`、`arrays`、dtype 策略、形状策略、广播策略、`valid_tuple_axes` 和 `indices` 等。
- **Django** `hypothesis.extra.django` 提供 `from_field`、`from_form`、`from_model`、`register_field_strategy`，以及兼容 Django 测试事务的 `SimpleTestCase`、`TestCase`、`TransactionTestCase`、`LiveServerTestCase` 和 `StaticLiveServerTestCase`。
- **Lark** `hypothesis.extra.lark.from_lark` 根据 Lark grammar 生成字符串。
- **dateutil / pytz** 两个模块都提供 `timezones()`。`pytz` 版本在源码中标为弃用，标准库时区策略是 `strategies.timezones()`。
- **Redis** `hypothesis.extra.redis.RedisExampleDatabase` 将样例数据库存储到 Redis。
- **dpcontracts** `hypothesis.extra.dpcontracts.fulfill` 将契约转换为 Hypothesis 测试装饰器。
- **Ghostwriter** `hypothesis.extra.ghostwriter` 提供 `magic`、`fuzz`、`idempotent`、`roundtrip`、`equivalent`、`binary_operation` 和 `ufunc`，用于从函数或模块生成属性测试源码。
- **Codemods** `hypothesis.extra.codemods.refactor` 可把部分旧式 Hypothesis 用法改写为现代写法。
- **CLI** `hypothesis.extra.cli` 提供 `hypothesis write`、`hypothesis codemod` 和 `hypothesis fuzz` 命令入口，其中 `fuzz` 使用 HypoFuzz。
- **HypoFuzz** `hypothesis.extra.hypofuzz` 暴露 `in_hypofuzz_run()`，其余采集、语料库、Dashboard 和数据库模块主要服务于 `hypothesis fuzz` 命令。
- **pytest** 安装 Hypothesis 后会自动注册 `_hypothesis_pytestplugin`，支持 `--hypothesis-show-statistics`、`--hypothesis-profile`、`--hypothesis-verbosity`、`--hypothesis-seed` 和 `--hypothesis-explain` 等选项。

## 稳定性边界

主模块导出的顶层 API、内置策略、状态机、数据库和错误类型是普通用户应优先依赖的接口。`provisional`、`lowlevel`、`ObservabilityConfig` 的文档或源码明确允许较快变化。`internal`、`_internal`、以下划线名称以及 HypoFuzz 的内部实现不应作为应用代码的稳定依赖。
