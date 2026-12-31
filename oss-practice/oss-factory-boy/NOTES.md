# factory_boy 学习笔记

本文根据仓库中的 `README.rst` 和 `factory/` 源码整理。

## 解决的问题

`factory_boy` 是 Python 测试 fixtures 的替代方案。静态 fixture 往往需要预先覆盖大量组合，修改模型后也难以维护。它用声明式、可继承的 Factory 描述对象默认值，测试调用时只覆盖本次场景需要的字段，因此可以：

- 动态构造复杂对象，并用关键字参数覆盖字段或通过 `field__subfield` 向关联工厂传值。
- 使用 `build` 生成未持久化对象，使用 `create` 生成对象（ORM 专用工厂会持久化它），使用 `stub` 生成只有属性的桩对象，也可批量生成。
- 用 `LazyAttribute`、`LazyFunction`、`Sequence`、`Faker`、`Iterator` 等声明延迟计算、唯一序列、真实随机值或循环值。
- 用 `SubFactory`、`RelatedFactory` 和 `RelatedFactoryList` 表达对象关系，并保持父子工厂的构建策略和上下文。
- 用 `Params`、`Trait`、`Maybe`、post-generation hooks 表达可复用场景和生成后的副作用。
- 通过继承定义多个同模型工厂，支持 Django、SQLAlchemy、Mogo、MongoEngine 等 ORM，并保留扩展 `_build`、`_create` 等后端钩子。
- 通过 `factory.random` 统一管理 Faker 与 fuzzy 声明使用的随机状态，以便复现失败测试；`factory.debug()` 可临时打开生成日志。

最小模式如下：

```python
class UserFactory(factory.Factory):
    class Meta:
        model = User

    name = factory.Faker("name")
    email = factory.LazyAttribute(lambda user: user.name.lower() + "@example.com")
    serial = factory.Sequence(lambda n: n)
```

`UserFactory()` 使用 `Meta.strategy` 指定的默认策略，默认是 `create`。也可以显式调用 `UserFactory.build()`、`UserFactory.create()`、`UserFactory.stub()` 及对应的批量方法。

## 公开 API 清单

### `factory` 顶层导出

这些名称在 `factory/__init__.py` 中直接导出。

#### 工厂与策略

- `Factory`：普通工厂基类。通过 `class Meta: model = ...` 关联目标类。主要方法是 `build`、`build_batch`、`create`、`create_batch`、`stub`、`stub_batch`、`generate`、`generate_batch`、`simple_generate`、`simple_generate_batch`、`reset_sequence`。
- `StubFactory`：默认使用 `stub` 策略的工厂。
- `BaseDictFactory`、`DictFactory`：生成字典，后者默认模型为 `dict`。
- `BaseListFactory`、`ListFactory`：生成列表，后者默认模型为 `list`。
- `BUILD_STRATEGY`、`CREATE_STRATEGY`、`STUB_STRATEGY`：`generate` 和 `Meta.strategy` 使用的策略常量。
- `use_strategy(strategy)`：修改工厂默认策略的装饰器，源码标记为 deprecated，新的代码应设置 `class Meta: strategy = ...`。

#### 属性声明

属性声明放在 Factory 类体中，实例生成时才求值。

- `LazyFunction(function)`：调用无参数函数。
- `LazyAttribute(function)`：把当前正在构造的对象传给函数。
- `Transformer(default, transform=...)`：计算值后转换，也提供 `Transformer.Force` 绕过转换。
- `Sequence(function)`：把工厂序列号传给函数，适合生成递增或格式化唯一值。
- `LazyAttributeSequence(function)`：同时接收当前对象和序列号。
- `SelfAttribute(path, default=...)`：读取当前对象、父工厂或点号路径中的其他属性。
- `Iterator(iterable, cycle=True, getter=None)`：从迭代器依次取值，可循环，可用 `getter` 转换；实例方法 `reset()` 可重置。
- `ContainerAttribute(function, strict=True)`：同时接收当前对象和父级工厂容器链。
- `SubFactory(factory, **defaults)`：在属性求值阶段构造关联工厂。
- `Dict(params, dict_factory=...)`、`List(params, list_factory=...)`：用声明递归构造字典或列表。
- `Maybe(decider, yes_declaration=..., no_declaration=...)`：根据条件选择声明。
- `Trait(**overrides)`：放在 `Params` 中，用一个布尔参数成组启用字段覆盖。

#### 生成后声明

- `PostGeneration(function)`：目标对象生成后调用 `function(obj, create, extracted, **kwargs)`。
- `RelatedFactory(factory, factory_related_name='', **defaults)`：目标对象生成后再生成一个关联工厂对象。
- `RelatedFactoryList(factory, factory_related_name='', size=2, **defaults)`：目标对象生成后重复生成一组关联对象，`size` 可为整数或返回整数的函数。
- `PostGenerationMethodCall(method_name, *args, **kwargs)`：目标对象生成后调用指定方法，最多接受一个位置参数。

#### Faker、装饰器与快捷函数

- `Faker(provider, locale=None, **kwargs)`：调用 Faker provider 生成真实感数据。类方法 `Faker.override_default_locale(locale)` 提供临时默认语言环境，`Faker.add_provider(provider, locale=None)` 注册 provider。
- 声明装饰器：`lazy_attribute`、`sequence`、`lazy_attribute_sequence`、`iterator`、`container_attribute`、`post_generation`。
- 动态工厂：`make_factory(klass, **kwargs)`。
- 动态生成快捷函数：`build`、`build_batch`、`create`、`create_batch`、`stub`、`stub_batch`、`generate`、`generate_batch`、`simple_generate`、`simple_generate_batch`。声明通过关键字传入，可用 `FACTORY_CLASS` 指定 `Factory` 的替代基类。
- `debug(logger='factory', stream=None)`：上下文管理器，临时启用生成过程的 DEBUG 日志。
- `FactoryError`：顶层导出的基础异常。

### 模块级 API

这些名称可从对应模块导入。`factory.__init__` 对部分可选 ORM 模块使用了 `try/except ImportError`，所以缺少第三方依赖时模块不会出现在顶层命名空间。

#### `factory.fuzzy`

用于可复现的随机属性声明：`BaseFuzzyAttribute`、`FuzzyAttribute`、`FuzzyText`、`FuzzyChoice`、`FuzzyInteger`、`FuzzyDecimal`、`FuzzyFloat`、`FuzzyDate`、`BaseFuzzyDateTime`、`FuzzyNaiveDateTime`、`FuzzyDateTime`。其中日期时间类接受范围，可选地固定年、月、日、时、分、秒或微秒。

#### `factory.random`

- `randgen`：供 `factory.fuzzy` 与 `factory.Faker` 共享的 `random.Random` 实例。
- `get_random_state()`、`set_random_state(state)`：读取或恢复随机状态。
- `reseed_random(seed)`：根据 seed 重置两者共享的随机状态。

#### ORM 集成

- `factory.django.DjangoModelFactory`：Django 模型工厂，支持 `django_get_or_create`、`database`、`skip_postgeneration_save` 等 `Meta` 选项。
- `factory.django.DjangoOptions`、`DEFAULT_DB_ALIAS`、`Password`、`FileField`、`ImageField`、`mute_signals`、`get_model`：Django 配置类、默认数据库别名、专用声明、信号屏蔽装饰器和模型加载辅助函数。
- `factory.alchemy.SQLAlchemyModelFactory`：SQLAlchemy 工厂，支持 `sqlalchemy_session`、`sqlalchemy_session_factory`、`sqlalchemy_session_persistence`、`sqlalchemy_get_or_create`。
- `factory.alchemy.SQLAlchemyOptions`、`SESSION_PERSISTENCE_COMMIT`、`SESSION_PERSISTENCE_FLUSH`、`VALID_SESSION_PERSISTENCE_TYPES`：SQLAlchemy 配置类与会话持久化策略常量。
- `factory.mogo.MogoFactory`：Mogo 对象工厂，`create` 调用对象的 `save()`。
- `factory.mongoengine.MongoEngineFactory`：MongoEngine 对象工厂，文档对象的 `create` 调用 `save()`。

#### `factory.base` 与 `factory.declarations` 的扩展点

源码还提供了用于定制后端或编写新声明的基础类，包括 `BaseFactory`、`FactoryOptions`、`FactoryMetaClass`、`OptionDefault`、`StubObject`、`BaseDictFactory`、`BaseListFactory`，以及 `BaseDeclaration`、`ParameteredAttribute`、`Parameter`、`SimpleParameter`、`PostGenerationDeclaration`、`PostGenerationContext`、`OrderedDeclaration`。`factory.declarations` 还暴露了 `Skip`、`SKIP` 和 `deepgetattr` 等声明辅助对象。这些类主要是扩展和实现层 API，普通工厂通常直接使用顶层导出的名称即可。

#### `factory.errors`

异常层次包括 `FactoryError`、`AssociatedClassError`、`UnknownStrategy`、`UnsupportedStrategy`、`CyclicDefinitionError`、`InvalidDeclarationError`。

## 关键约定

- `Meta.model` 是最终要构造的类，也可以由框架专用工厂解析字符串路径。
- `Meta.abstract=True` 的工厂只提供默认声明，不能直接生成对象；没有模型的工厂也会被视为 abstract。
- `Meta.inline_args` 指定传给模型构造函数的位置参数，`Meta.exclude` 排除只用于计算的字段，`Meta.rename` 重命名最终传给模型的字段。
- `Params` 参数参与声明计算，但不会作为字段传入最终模型；`Trait` 是批量覆盖字段的常用实现。
- `SubFactory` 会继承外层的 build/create/stub 策略。调用时通过 `child__field=value` 覆盖子工厂字段。
- 序列计数器可用 `Factory.reset_sequence(value=None, force=False)` 重置，继承同一模型的工厂可能共享计数器。

## 本地示例 01：基本用法

示例文件是 `examples_local/ex01_basic.py`。它定义了一个 `User` 数据类和对应的 `UserFactory`，用 `Sequence` 生成用户名，用 `LazyAttribute` 根据用户名生成邮箱，并分别调用 `build`、`create` 和 `stub`。

在仓库根目录运行：

```sh
python3 examples_local/ex01_basic.py
```

实际输出：

```text
build: User(username='user0', email='user0@example.com')
create: User(username='custom', email='custom@example.com')
stub: 'user2', 'user2@example.com'
```

当前练习环境没有安装 `Faker`，也没有生成 `factory_boy` 的发行版元数据。示例文件只在导入失败时提供最小的本地导入兜底，仍优先从本仓库目录导入 `factory`，且示例本身没有使用 Faker 声明。

## 本地示例 02：关联工厂与参数组合

示例文件是 `examples_local/ex02_more.py`。它使用 `SubFactory` 生成嵌套的 `Address`，通过 `address__city` 和 `address__country` 覆盖子工厂字段。`Params.include_note` 配合 `Maybe` 控制可选字段，`Params.priority` 使用 `Trait` 一次覆盖订单状态。

在仓库根目录运行：

```sh
python3 examples_local/ex02_more.py
```

实际输出：

```text
custom address: Order(number=1, address=Address(city='Sydney', country='AU', code='A000'), status='pending', note='created for the example')
priority order: Order(number=2, address=Address(city='Paris', country='CA', code='A001'), status='priority', note=None)
```

## 本地示例 03：边界情况

示例文件是 `examples_local/ex03_edge.py`。它检查空字符串与 Unicode 特殊字符作为字段值时可以正常生成对象，也展示了空 `Iterator`、未知嵌套覆盖和没有设置 `Meta.model` 时的异常。

在仓库根目录运行：

```sh
python3 examples_local/ex03_edge.py
```

实际输出：

```text
empty and special values: Message(title='', body='  你好 / café 🚀  ', token='')
empty iterator: StopIteration
unknown nested override: InvalidDeclarationError
missing model: FactoryError: Cannot generate instances of abstract factory MissingModelFactory; Ensure MissingModelFactory.Meta.model is set and MissingModelFactory.Meta.abstract is either not set or False.
```

## 本地示例 04：电商订单

示例文件是 `examples_local/ex04_real.py`。它模拟一个小型结算流程，`OrderFactory` 通过 `SubFactory` 生成客户和订单项，`priority` Trait 修改订单状态，`line_items` post-generation hook 根据传入数量创建订单项并计算总价。`line_items__quantity` 展示了把参数传给 post-generation hook 生成的子对象。

在仓库根目录运行：

```sh
python3 examples_local/ex04_real.py
```

实际输出：

```text
order: Order(number='ORD-0000', customer=Customer(username='checkout-user', email='checkout-user@example.test'), status='priority', items=[OrderItem(product=Product(sku='SKU-000', name='Widget 0', unit_price=Decimal('19.90')), quantity=2, line_total=Decimal('39.80')), OrderItem(product=Product(sku='SKU-001', name='Widget 1', unit_price=Decimal('19.90')), quantity=2, line_total=Decimal('39.80'))], total=Decimal('79.60'))
item count: 2
total: 79.60
```

## 本地测试

测试文件是 `test_local.py`，使用 `unittest` 覆盖基本的 build/create/stub 与批量生成、序列重置、SubFactory 嵌套覆盖、Params/Trait/Maybe、post-generation、空批次、空字符串、`None`、空迭代器和极大序列号，也覆盖非法策略、UnsupportedStrategy、错误的声明参数和共享序列重置限制。

运行命令：

```sh
python3 -m unittest -v test_local.py
```

结果：`Ran 13 tests in 0.006s`，全部通过。新增测试覆盖 `ex05_compose.py` 的 UUID、UTC datetime、Decimal 和 JSON 序列化，以及 `ex06_options.py` 的 Meta 选项、单次序列覆盖和 StubObject。

## 本地示例 05：组合标准库

示例文件是 `examples_local/ex05_compose.py`。它用 `dataclasses` 定义审计事件，使用 `datetime` 固定时间、`uuid.uuid5` 生成确定性 ID、`Decimal` 表示金额，再用 `json.dumps` 序列化工厂批量生成的对象。`LazyAttribute` 让 JSON payload 引用同一个事件 ID。

在仓库根目录运行：

```sh
python3 examples_local/ex05_compose.py
```

实际输出：

```text
id types: ['UUID', 'UUID']
json: [{"amount": "12.50", "created_at": "2024-01-02 03:04:05+00:00", "event_id": "02afd893-562f-58c1-a5df-cf9104ad84e9", "payload": {"event_id": "02afd893-562f-58c1-a5df-cf9104ad84e9", "kind": "created"}}, {"amount": "12.50", "created_at": "2024-01-02 03:04:05+00:00", "event_id": "0c9e6c57-1902-5d2a-ba5a-7a7ea2e49fe2", "payload": {"event_id": "0c9e6c57-1902-5d2a-ba5a-7a7ea2e49fe2", "kind": "created"}}]
```

## 内部实现

以下流程来自 `factory/base.py`、`factory/builder.py`、`factory/declarations.py` 和 `docs/internals.rst`。

### 工厂类的创建

- `FactoryMetaClass.__new__` 在定义工厂子类时取出 `Meta` 和 `Params`，创建并挂到类上的 `FactoryOptions` 实例，然后调用 `contribute_to_class` 完成配置。
- `FactoryOptions` 保存模型类、策略、继承来的声明、参数、序列计数器引用，以及分开的 `pre_declarations` 和 `post_declarations`。`OptionDefault` 负责默认值、继承规则和选项检查。
- 元类扫描继承链和当前类的 `vars()`。具有 builder phase 的对象一定是声明，普通非私有类属性也会被当作静态声明。父类声明先合并，子类同名值覆盖父类值。
- `Params` 中的普通值会包装为 `SimpleParameter`。参数对象按 `OrderedBase` 的创建计数排序，`Trait` 通过 `Maybe` 为一组字段建立覆盖声明。参数的反向依赖会转换成依赖图，发现环时抛出 `CyclicDefinitionError`。

### 声明的组织与调用时覆盖

- `DeclarationSet` 用两个映射保存数据。`declarations` 保存顶层字段，`contexts` 保存顶层字段的嵌套上下文。
- 名称按 `__` 只切分一次，例如 `address__city` 变成顶层字段 `address` 和上下文键 `city`。没有对应顶层声明时，`update` 抛出 `InvalidDeclarationError`。
- `parse_declarations` 将类级声明与调用参数合并，再根据 builder phase 分为属性阶段和实例化后阶段。对能够捕获覆盖值的声明，直接值会放入空字符串键，供该声明处理。
- `BaseDeclaration` 的 `evaluate_pre` 会先合并默认上下文与调用上下文。上下文中含有声明时，会递归使用 `DictFactory` 展开它们。`PostGenerationDeclaration` 则在对象生成后把空字符串键提取为 `value`，其余键放进 `extra`。

### 一次生成的步骤

1. `Factory.__call__` 根据 `_meta.strategy` 选择 `build`、`create` 或 `stub`。显式入口会直接传入对应策略，最终都进入 `BaseFactory._generate`。
2. `_generate` 创建 `StepBuilder`。它保存当前工厂选项、策略和调用参数，并从参数中取出特殊的 `__sequence`。
3. `StepBuilder.build` 调用 `parse_declarations`，选择序列值。强制序列值优先，其次是 `__sequence`，最后调用 `FactoryOptions.next_sequence()`。
4. `BuildStep` 保存当前步骤的 builder、序列值、已解析属性和父步骤。它的 `chain` 由当前 stub 加父级 stub 组成，供 `SelfAttribute` 和 `ContainerAttribute` 向上查找。
5. `Resolver` 采用惰性求值。访问尚未计算的字段时，`__getattr__` 调用声明的 `evaluate_pre` 并缓存结果。字段名进入 `pending` 后再次被访问就表示惰性声明成环，会抛出 `CyclicDefinitionError`。
6. 解析后的属性交给 `FactoryOptions.prepare_arguments`。该方法依次调用 `_adjust_kwargs`，删除 `exclude`、`Params` 和 `SKIP` 字段，执行 `rename`，再提取 `inline_args`。
7. `FactoryOptions.instantiate` 按策略调用 `_build`、`_create`，或直接创建 `StubObject`。之后按声明创建顺序执行所有 post-generation 声明，最后把结果交给 `_after_postgeneration`。

### 递归工厂与序列计数器

- `SubFactory` 通过 `_FactoryWrapper` 延迟解析工厂类或导入路径，然后调用当前 `BuildStep.recurse`。递归 builder 复用外层策略，所以外层 build/create/stub 会传递给子工厂。
- `Dict` 和 `List` 是带固定 `FORCE_SEQUENCE` 的 `SubFactory`。它们把映射键或列表下标转换成子工厂声明，并与父步骤共享序列值。
- 每个顶层工厂的 `FactoryOptions` 持有一个 `_Counter`。当子工厂模型是父工厂模型的子类时，`counter_reference` 指向父工厂，因此继承链共享计数器。`reset_sequence` 默认只允许在计数器根工厂上调用，`force=True` 才能从子类重置。
- `OrderedBase` 给声明和参数记录全局创建序号，`sort_ordered_objects` 用这个序号恢复类体声明的顺序。

### 随机状态与扩展点

- `factory.random.randgen` 是 fuzzy 声明使用的 `random.Random`。`get_random_state` 和 `set_random_state` 同步 Faker 的随机生成器，`reseed_random` 用新的 seed 生成并设置状态。
- 后端集成通过覆写 `_build`、`_create`、`get_model_class`、`_adjust_kwargs` 和 `_after_postgeneration` 实现。Django、SQLAlchemy、Mogo 和 MongoEngine 工厂都沿用相同的 `StepBuilder` 与声明解析流程，只替换最终实例化或持久化动作。

## 本地示例 06：不常用选项

示例文件是 `examples_local/ex06_options.py`。`MeasurementFactory.Meta` 使用 `inline_args` 将 `x`、`y` 作为位置参数，使用 `exclude` 保留只用于声明的 `unit`，使用 `rename` 把工厂字段 `label` 改成模型字段 `name`。示例还用 `__sequence` 覆盖单次调用的序列值，并通过 `StubFactory` 展示默认 stub 策略。

在仓库根目录运行：

```sh
python3 examples_local/ex06_options.py
```

实际输出：

```text
normal: Measurement(x=0, y=0, name='sample')
forced sequence: Measurement(x=42, y=84, name='forced')
stub strategy: StubObject('local', True)
```

## 本地示例 07：Unicode 与中文

示例文件是 `examples_local/ex07_unicode.py`。它在声明中使用中文、日文、韩文、英文、全角标点和 emoji，使用 `LazyAttribute` 拼接中文问候语，并通过 `json.dumps(ensure_ascii=False)` 保留 Unicode 原文。

在仓库根目录运行：

```sh
python3 examples_local/ex07_unicode.py
```

实际输出：

```text
names: ['用户 0 · 東京', '用户 1 · 東京']
greeting: 你好，用户 0 · 東京！🌏
json: [{"display_name": "用户 0 · 東京", "greeting": "你好，用户 0 · 東京！🌏", "tags": ["中文", "日本語", "한국어", "English", "🚀"]}, {"display_name": "用户 1 · 東京", "greeting": "你好，用户 1 · 東京！🌏", "tags": ["中文", "日本語", "한국어", "English", "🚀"]}]
```
