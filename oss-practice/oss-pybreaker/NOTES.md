# PyBreaker 阅读笔记

## 解决的问题

PyBreaker 是一个纯 Python 的线程安全熔断器实现，用来包裹数据库、消息队列、HTTP 服务等容易失败的集成操作。它按照连续失败次数判断依赖是否不健康，在依赖恢复前快速拒绝调用，避免一个子系统的故障拖垮整个应用。

熔断器默认允许 5 次连续失败，达到 `fail_max` 后进入打开状态。打开状态下的调用不会执行真实函数，而是立即抛出 `CircuitBreakerError`。经过 `reset_timeout` 秒后，熔断器进入半开状态并尝试调用。成功调用达到 `success_threshold` 次后回到关闭状态，试调用失败则重新打开。

库还提供以下能力

- 用异常类型或判断异常的 callable 排除业务异常，使其不计为系统故障
- 注册多个监听器，接收调用前、成功、失败和状态变化事件
- 通过装饰器、显式 `call`、`calling()` 上下文管理器保护同步代码
- 可选地保护 Tornado 异步调用和生成器函数
- 通过属性和方法监控、手动打开、半开或关闭熔断器
- 使用进程内存储，或使用 Redis 在多个进程间共享状态

## 状态模型

- `closed` 是正常状态。调用成功会清零失败计数，系统异常会增加失败计数，达到阈值后打开熔断器。
- `open` 是快速失败状态。只有重置超时已过，下一次调用才会转入半开状态。
- `half-open` 允许试调用。成功次数达到 `success_threshold` 后关闭，失败会重新打开。
- `exclude` 中的异常类型及其子类，或使过滤 callable 返回真值的异常，会按成功路径处理，不会触发熔断。
- `throw_new_error_on_trip=True` 时，达到失败阈值或半开试调用失败会抛出新的 `CircuitBreakerError`。设为 `False` 时重新抛出原异常。打开状态下被拒绝的调用仍抛出 `CircuitBreakerError`。

## 模块导出的 API

`src/pybreaker/__init__.py` 的 `__all__` 明确导出以下名称。

### 常量

- `STATE_CLOSED`，值为 `"closed"`
- `STATE_OPEN`，值为 `"open"`
- `STATE_HALF_OPEN`，值为 `"half-open"`

### `CircuitBreaker`

构造参数如下

- `fail_max=5`，允许的连续系统失败次数
- `reset_timeout=60`，打开状态持续的秒数
- `success_threshold=1`，半开状态恢复关闭所需的连续成功次数
- `exclude=None`，要排除的异常类型或异常过滤 callable
- `listeners=None`，初始监听器序列
- `state_storage=None`，默认使用 `CircuitMemoryStorage(STATE_CLOSED)`
- `name=None`，用于日志和监听器的可选名称
- `throw_new_error_on_trip=True`，控制达到阈值时抛出新错误还是原错误

调用与包装方法

- `call(func, *args, **kwargs)` 按当前状态调用同步函数
- `calling()` 返回用于 `with` 语句的上下文管理器
- `call_async(func, *args, **kwargs)` 按当前状态调用 Tornado 异步函数，需要安装 Tornado
- `__call__` 让实例作为装饰器使用。传入 `__pybreaker_call_async=True` 时使用异步路径

状态与管理方法

- `open()` 打开熔断器，并返回 `throw_new_error_on_trip` 的当前值
- `half_open()` 手动进入半开状态
- `close()` 手动关闭熔断器并清零半开成功计数
- `state` 获取或设置缓存的状态对象
- `current_state` 获取状态字符串

监控与配置属性

- `fail_counter` 当前连续失败数，只读
- `success_counter` 当前半开连续成功数，只读
- `fail_max` 获取或设置失败阈值
- `reset_timeout` 获取或设置重置超时
- `success_threshold` 获取或设置恢复所需的成功阈值
- `name` 获取或设置名称
- `excluded_exceptions` 获取排除项元组
- `listeners` 获取已注册监听器元组

排除项与监听器管理

- `is_system_error(exception)` 判断异常是否应计为系统故障
- `add_excluded_exception(exception)` 添加一个排除项
- `add_excluded_exceptions(*exceptions)` 添加多个排除项
- `remove_excluded_exception(exception)` 移除排除项
- `add_listener(listener)` 添加监听器
- `add_listeners(*listeners)` 添加多个监听器
- `remove_listener(listener)` 移除监听器

### `CircuitBreakerListener`

这是可继承的监听器基类，默认回调都是空操作。可覆写以下方法

- `before_call(cb, func, *args, **kwargs)` 调用受保护函数前触发
- `failure(cb, exc)` 受保护函数产生失败时触发
- `success(cb)` 受保护函数成功时触发
- `state_change(cb, old_state, new_state)` 熔断器状态改变时触发

### `CircuitBreakerError`

熔断器拒绝调用，或在配置为抛出新错误时达到失败阈值，会使用此异常通知调用方。

### `CircuitMemoryStorage`

`CircuitMemoryStorage(state)` 在当前进程内保存状态、失败计数、半开成功计数和最近打开时间。它是 `CircuitBreaker` 的默认存储。

### `CircuitRedisStorage`

`CircuitRedisStorage(state, redis_object, namespace=None, fallback_circuit_state=STATE_CLOSED, cluster_mode=False)` 使用 Redis 保存熔断器状态和计数。Redis 连接不能使用 `decode_responses=True`。多个独立熔断器共用 Redis 时，应为每个实例设置不同的 `namespace`。Redis 不可用时读取状态会使用 `fallback_circuit_state`，写入和计数操作会记录错误并采用存储类的安全默认值。

## 源码中定义但未列入 `__all__` 的类型

`CircuitBreakerStorage` 是自定义存储的基础接口，要求实现状态、失败计数、成功计数和打开时间的读写，以及相应的计数增减方法。`CircuitBreakerState`、`CircuitClosedState`、`CircuitOpenState` 和 `CircuitHalfOpenState` 实现状态机行为，源码没有把它们列入模块的明确导出 API。

## 阅读备注

README 的 Requirements 部分写的是 Python 3.10+，而 `pyproject.toml` 的 `requires-python` 写的是 `>=3.9`。源码也包含对 Python 3.10 及更早版本的兼容处理。
