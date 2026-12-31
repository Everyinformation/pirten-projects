# Faker 源码笔记

## 解决的问题

Faker 是一个用于生成随机、结构合理的假数据的 Python 库。它把姓名、地址、公司、网络信息、日期、文本、账号标识等数据封装成可调用的 Provider 方法，适合数据库初始化、测试数据和压力测试、XML 或其他文档填充，以及生产数据匿名化。

源码版本为 `40.83.0`，README 声明支持 Python 3.10 及以上。数据可以按 locale 本地化，单个 `Faker` 可以使用一个 locale，也可以在多个 locale 之间随机选择或按权重选择。Provider 没有目标 locale 时会回退到该 Provider 的默认 locale，最终默认 locale 是 `en_US`。`use_weighting=True` 会尽量匹配数据集中的现实频率，关闭后各元素等概率且通常更快。

## 运行结构

- `faker.Faker` 是面向使用者的代理类。它创建一个或多个 `Generator`，把 Provider 的方法动态暴露为 `fake.name()`、`fake.address()` 等调用。
- `faker.factory.Factory` 负责按 locale 导入 Provider 模块、选择本地化实现并组装 `Generator`。
- `faker.generator.Generator` 保存 Provider、随机数实例和格式化逻辑。Provider 加入后，其公开可调用方法会被注册为 Generator formatter。
- `faker.providers` 下的 Provider 以数据集和算法实现具体 fake。locale 子包通常提供同名 `Provider` 的本地化或覆盖实现。
- 多 locale 模式下，`Faker` 会选择支持某个方法的 Generator。传入 `dict` 或 `OrderedDict` 时，值作为 locale 选择权重。

## 顶层公开入口

`faker/__init__.py` 导出以下名称。

- `faker.Faker`
- `faker.Generator`
- `faker.Factory`
- `faker.VERSION`

### `Faker`

构造函数接受 `locale`、`providers`、`generator`、`includes`、`use_weighting` 和其他配置。`locale` 可以是字符串、locale 序列，或 `{locale: weight}` 映射。字符串中的连字符会转换为下划线。

公开方法和属性包括以下内容。

- 类方法 `Faker.seed(seed=None)`，设置所有 Generator 共用的随机数种子。
- `seed_instance(seed=None)`，为每个内部 Generator 建立并设置独立随机数实例。
- `seed_locale(locale, seed=None)`，只设置指定 locale 的 Generator。
- `random` 属性，在单 locale 模式下读写 `random.Random` 实例。
- `locales`、`weights`、`factories` 属性，以及 `items()`。
- `fake["en_US"]` 形式的 locale 访问。在多 locale 模式下返回对应的 `Faker`。
- `unique` 属性。其 `clear()` 清空已见值，`exclude_types(types)` 返回跳过指定返回类型的唯一性代理，随后可以调用任意 fake 方法。
- `optional` 属性。它可以调用任意 fake 方法，并用 `prob=0..1` 控制返回 `None` 的概率。
- Provider 提供的所有动态方法，以及单 locale 模式下代理到 Generator 的方法，例如 `add_provider()`、`format()`、`parse()`。

`fake.unique.some_method()` 会在同一方法和参数组合下避免重复值，尝试 1000 次仍无法得到新值时抛出 `UniquenessException`。唯一值要求参数和返回值可转换为可哈希形式。

### `Generator`

- Provider 管理 `add_provider(provider)`、`provider(name)`、`get_providers()`。
- Formatter 管理 `format(formatter, *args, **kwargs)`、`get_formatter(name)`、`set_formatter(name, formatter)`。
- 参数组管理 `set_arguments(group, argument, value)`、`get_arguments(group, argument=None)`、`del_arguments(group, argument=None)`。
- 模板解析 `parse(text)`，替换 `{{ name }}` 或 `{{ pyint:small }}` 形式的 token。
- 随机数相关的 `random` 属性、`seed(seed=None)` 类方法和 `seed_instance(seed=None)`。

### `Factory`

主要入口是 `Factory.create(locale=None, providers=None, generator=None, includes=None, use_weighting=True, **config)`。它验证 locale，按 `faker.config.PROVIDERS` 的默认顺序加载 Provider，并把 `includes` 中的自定义 Provider 模块追加进去。

## Provider API

### 基础 Provider

`faker.providers.BaseProvider` 是自定义 Provider 的基类。它公开以下通用能力。

- locale 选择 `locale()`、`language_code()`。
- 随机数 `random_int()`、`random_digit()`、`random_digit_not_null()`、`random_digit_above_two()`、`random_digit_or_empty()`、`random_digit_not_null_or_empty()`、`random_number()`。
- 随机字符和抽样 `random_letter()`、`random_letters()`、`random_lowercase_letter()`、`random_uppercase_letter()`、`random_elements()`、`random_choices()`、`random_element()`、`random_sample()`、`randomize_nb_elements()`。
- 模板替换 `numerify()`、`lexify()`、`bothify()`、`hexify()`。常见占位符分别是数字、字母、数字加字母和十六进制字符。

`faker.providers.DynamicProvider` 接收 `provider_name` 和元素列表，动态增加同名 fake 方法。它公开 `add_element(element)` 和 `get_random_value(use_weighting=True)`，适合从外部列表提供数据。

### 内置 Provider

下面列出各 Provider 根模块中定义的基础公开方法。`faker.providers.<category>.<locale>.Provider` 会继承这些方法，部分 locale 还会增加本地化方法或覆盖数据。所有这些方法都会以同名属性暴露在 `Faker` 实例上。

| Provider 模块 | 基础公开方法 |
| --- | --- |
| `address` | `city_suffix`、`street_suffix`、`building_number`、`city`、`street_name`、`street_address`、`postcode`、`address`、`country`、`country_code`、`current_country_code`、`current_country` |
| `automotive` | `license_plate`、`vin` |
| `bank` | `aba`、`bank_country`、`bank`、`bban`、`iban`、`swift8`、`swift11`、`swift` |
| `barcode` | `ean`、`ean8`、`ean13`、`localized_ean`、`localized_ean8`、`localized_ean13` |
| `color` | `color_name`、`safe_color_name`、`hex_color`、`safe_hex_color`、`rgb_color`、`rgb_css_color`、`color`、`color_rgb`、`color_rgb_float`、`color_hsl`、`color_hsv` |
| `company` | `company`、`company_suffix`、`catch_phrase`、`bs` |
| `credit_card` | `credit_card_provider`、`credit_card_number`、`credit_card_expire`、`credit_card_full`、`credit_card_security_code` |
| `currency` | `currency`、`currency_code`、`currency_name`、`currency_symbol`、`cryptocurrency`、`cryptocurrency_code`、`cryptocurrency_name`、`pricetag` |
| `date_time` | `unix_time`、`time_delta`、`date_time`、`date_time_ad`、`iso8601`、`date`、`date_object`、`time`、`time_object`、`date_time_between`、`date_between`、`future_datetime`、`future_date`、`past_datetime`、`past_date`、`date_time_between_dates`、`date_between_dates`、`date_time_this_century`、`date_time_this_decade`、`date_time_this_year`、`date_time_this_month`、`date_this_century`、`date_this_decade`、`date_this_year`、`date_this_month`、`time_series`、`am_pm`、`day_of_month`、`day_of_week`、`month`、`month_name`、`year`、`century`、`timezone`、`pytimezone`、`date_of_birth` |
| `doi` | `doi` |
| `emoji` | `emoji` |
| `file` | `mime_type`、`file_name`、`file_extension`、`file_path`、`unix_device`、`unix_partition` |
| `geo` | `coordinate`、`latitude`、`longitude`、`latlng`、`local_latlng`、`location_on_land` |
| `internet` | `email`、`safe_domain_name`、`safe_email`、`free_email`、`company_email`、`free_email_domain`、`ascii_email`、`ascii_safe_email`、`ascii_free_email`、`ascii_company_email`、`user_name`、`hostname`、`domain_name`、`domain_word`、`dga`、`tld`、`http_method`、`http_status_code`、`url`、`ipv4_network_class`、`ipv4`、`ipv4_private`、`ipv4_public`、`ipv6`、`mac_address`、`port_number`、`uri_page`、`uri_path`、`uri_extension`、`uri`、`slug`、`image_url`、`iana_id`、`ripe_id`、`nic_handle`、`nic_handles` |
| `isbn` | `isbn13`、`isbn10` |
| `job` | `job`、`job_female`、`job_male` |
| `lorem` | `get_words_list`、`words`、`word`、`sentence`、`sentences`、`paragraph`、`paragraphs`、`text`、`texts` |
| `misc` | `boolean`、`null_boolean`、`binary`、`md5`、`sha1`、`sha256`、`uuid4`、`uuid1`、`uuid7`、`password`、`zip`、`tar`、`image`、`dsv`、`csv`、`tsv`、`psv`、`json_bytes`、`json`、`xml`、`fixed_width` |
| `passport` | `passport_dob`、`passport_owner`、`passport_number` |
| `person` | `name`、`first_name`、`last_name`、`name_male`、`name_nonbinary`、`name_female`、`first_name_male`、`first_name_nonbinary`、`first_name_female`、`last_name_male`、`last_name_nonbinary`、`last_name_female`、`prefix`、`prefix_male`、`prefix_nonbinary`、`prefix_female`、`suffix`、`suffix_male`、`suffix_nonbinary`、`suffix_female`、`language_name` |
| `phone_number` | `phone_number`、`country_calling_code`、`msisdn` |
| `profile` | `simple_profile`、`profile` |
| `python` | `pyobject`、`pybool`、`pystr`、`pystr_format`、`pyfloat`、`pyint`、`pydecimal`、`pytuple`、`pyset`、`pylist`、`pyiterable`、`pydict`、`pystruct`、`enum` |
| `sbn` | `sbn9` |
| `ssn` | `ssn` |
| `user_agent` | `mac_processor`、`linux_processor`、`user_agent`、`chrome`、`firefox`、`safari`、`opera`、`internet_explorer`、`windows_platform_token`、`linux_platform_token`、`mac_platform_token`、`android_platform_token`、`ios_platform_token` |

自定义 Provider 只需继承 `BaseProvider` 并实现公开方法，然后调用 `fake.add_provider(MyProvider)`。README 还展示了通过 `DynamicProvider` 注入外部元素列表的方式。

## 其他公开支持入口

- `faker.exceptions` 提供 `BaseFakerException`、`UniquenessException` 和 `UnsupportedFeature`。
- `faker.cli.execute_from_command_line()`、`Command`、`print_doc()` 和 `print_provider()` 支持命令行。安装后的命令是 `faker`，源码目录中可以使用 `python -m faker`。常用选项包括 `--version`、`-l/--lang`、`-r/--repeat`、`-s/--sep`、`-o`、`--seed` 和 `-i/--include`。
- `faker.contrib.pytest.plugin` 提供 `faker` fixture。`faker_locale`、`faker_session_locale` 和 `faker_seed` fixture 可以控制 locale 与种子。
- `faker.decode.unidecode(text)` 提供源码内置的基础字符转写功能。
- `faker.config` 暴露 `DEFAULT_LOCALE`、`AVAILABLE_LOCALES`、`PROVIDERS` 和 `META_PROVIDERS_MODULES`，用于查看默认配置。
- `faker.documentor.Documentor` 提供 `get_formatters()`、`get_provider_formatters()` 和 `get_provider_name()`，供 CLI 和文档生成使用。`faker.documentor.FakerEnum` 是 `enum` Provider 示例使用的辅助枚举。
- `faker.typing` 提供 `CreditCard`、`Country` 等数据类型和 `SeedType`、`DateParseType` 等类型别名。

## 示例运行记录

示例文件是 `examples_local/ex01_basic.py`。它从当前项目目录导入 `faker.Faker`，固定实例种子后生成姓名、邮箱和地址。运行命令如下。

```console
$ python3 -m examples_local.ex01_basic
name: Jessica Smith
email: powerschristopher@example.com
address:
59797 Christopher Station
Port Alexisfort, FM 33246
```

第二个示例是 `examples_local/ex02_more.py`。它组合使用带权重的多 locale 构造、`use_weighting=False`、locale 下标访问和 `unique` 代理。

```console
$ python3 -m examples_local.ex02_more
locales: ['en_US', 'ja_JP']
weights: [2, 1]
selected_name: Denise Stanton
japanese_name: 山田 裕美子
unique_first_names: ['学', '拓真', '桃子']
after_clear: Summer
```

第三个示例是 `examples_local/ex03_edge.py`。它保留 Unicode 特殊字符，检查空模板，并捕获未知 formatter、负数位数、非法 locale、空 `DynamicProvider` 和非法 `optional` 概率产生的异常。

```console
$ python3 -m examples_local.ex03_edge
empty_parse: ''
special_parse: 保留 ★ Nicholas Torres 😀
special_numerify: ID 65559
unknown_formatter: AttributeError: Unknown formatter 'missing_formatter' with locale 'en_US'
negative_digits: ValueError: The digit parameter must be greater than or equal to 0.
invalid_locale: AttributeError: Invalid configuration for faker locale `xx_YY`
empty_dynamic_provider: ValueError: Elements should be a list of values the provider samples from
invalid_optional_probability: ValueError: prob must be between 0 and 1
```

第四个示例是 `examples_local/ex04_real.py`。它模拟测试环境中的用户 fixture 生成器，固定种子后批量生成唯一 UUID、姓名、安全邮箱、职业和单行地址，再输出 JSON。`safe_email()` 使用示例域名，数据只用于演示和测试。

```console
$ python3 -m examples_local.ex04_real
[
  {
    "id": "21bade02-6a6a-4768-b2ed-66ffdcc99396",
    "name": "James Morris",
    "email": "zacharyjohnson@example.com",
    "job": "Designer, industrial/product",
    "address": "02822 Martinez Stravenue Apt. 937, West Matthewmouth, MH 22551"
  },
  {
    "id": "5b05816f-ac0e-46d5-9613-2dfb84492cd4",
    "name": "Jennifer Rodgers",
    "email": "maxwellcastro@example.com",
    "job": "Prison officer",
    "address": "2924 Ramirez Corner Apt. 667, Perezbury, CT 81844"
  },
  {
    "id": "ddd59451-8b41-4254-aa35-e3767266e139",
    "name": "Shane Diaz",
    "email": "allisonmiller@example.com",
    "job": "Best boy",
    "address": "0086 Laura Glen, Tuckerborough, NE 46627"
  }
]
```

## 本地 unittest 记录

`test_local.py` 使用标准库 `unittest` 覆盖基本生成、实例种子、formatter 和模板解析、多 locale、唯一值与可选值代理、`DynamicProvider` 以及 `Factory.create`。运行命令和结果如下。

```console
$ python3 -m unittest -v test_local.py
Ran 7 tests
OK
```

第 7 步在 `test_local.py` 增加了边界测试，覆盖空字符串、`None` locale、零长度文本、固定数值范围、非法数值范围、过短文本、非法构造参数、空 `DynamicProvider` 和 `optional` 概率边界。运行本地测试文件的全部用例如下。

```console
$ python3 -m unittest -v test_local.py
Ran 12 tests
OK
```

尝试仓库级 `python3 -m unittest -v` 时，发现的原有 pytest 测试因当前环境未安装 `pytest` 而产生 17 个导入错误。未联网安装依赖，`test_local.py` 的 12 个测试均通过。

第 8 步又增加了错误路径测试，覆盖未知 formatter、未知模板参数组、非法动态 Provider 名称、唯一抽样数量超限、`unique` 访问非函数属性和非法随机种子。运行 `test_local.py` 的全部测试后结果为 17 个通过。

```console
$ python3 -m unittest -v test_local.py
Ran 17 tests
OK
```

## 标准库组合示例

`examples_local/ex05_compose.py` 将 Faker 与 `datetime`、`decimal`、`csv`、`io`、`statistics` 和 `json` 组合起来，生成固定时间范围内的测试事件 CSV，再读取 CSV 并计算金额均值。时间范围固定为 2024 年 1 月，便于复现。

```console
$ python3 -m examples_local.ex05_compose
csv:
id,email,amount,occurred_at
001d5229-877f-47b2-ac5c-6316f266f24a,teresa93@example.org,81.17,2024-01-12T11:32:23.701618+00:00
6022e729-fb64-4d4d-b628-587ec46bc129,jenkinscheyenne@example.net,22.01,2024-01-16T07:21:28.963226+00:00
c93c3fbd-fb31-436d-ba59-c162b54e8daa,wmorse@example.net,34.30,2024-01-28T08:46:03.200302+00:00
summary:
{
  "row_count": 3,
  "average_amount": "45.83",
  "first_event_year": 2024
}
```

## 较少使用的选项示例

`examples_local/ex06_options.py` 展示 `random_elements()` 的 `OrderedDict`、`length`、`unique` 和 `use_weighting`，`color()` 的色相范围与输出格式，`profile(fields=...)` 字段筛选，`unique.exclude_types()`，以及多 locale 下的 `seed_locale()`。

```console
$ python3 -m examples_local.ex06_options
uniform_choices: ['small', 'large', 'small', 'small', 'small']
unique_sample: ['a', 'b']
bounded_color: rgb(8, 87, 107)
selected_profile: {'job': 'Banker', 'name': 'Mr. David Little'}
excluded_bool_uniqueness: [False, False, False]
seeded_locale_name: 鈴木 太郎
```

## 示例单元测试补充

第 11 步在 `test_local.py` 中增加了对 `ex05_compose.build_event_csv()` 的字段、金额、时间、唯一 ID 和可复现性测试，并捕获 `ex06_options.main()` 的输出，检查各选项的结果形状。

```console
$ python3 -m unittest -v test_local.py
Ran 19 tests
OK
```

第 14 步增加了 `subTest` 参数化风格的多用例测试，覆盖多个 locale 的 formatter、多种 formatter 返回类型，以及 Unicode、ASCII、点号选项下的 `slugify()` 输入。运行全部本地测试后的结果如下。

```console
$ python3 -m unittest -v test_local.py
Ran 22 tests
OK
```

## 内部实现

### 配置发现与 Provider 装配

- `faker.config` 在导入时调用 `find_available_providers()`。该函数通过 `pkgutil.iter_modules()` 扫描 `faker.providers` 的子包，并返回排序后的模块路径。`find_available_locales()` 再扫描标记了 `localized = True` 的 Provider 子包，构成 `AVAILABLE_LOCALES`。
- `Factory.create()` 先把 locale 的连字符换成下划线，再经过 `locale.normalize()` 去掉编码后缀。它按 Provider 模块路径逐个实例化 Provider，把 `locale`、`use_weighting`、`__provider__` 和 `__lang__` 写入配置或实例属性。
- 本地化 Provider 由 `_find_provider_class()` 选择。这个方法使用无上限的 `lru_cache` 缓存 `(provider_path, locale)` 的查找结果。目标 locale 不存在时，先用 Provider 的 `default_locale`，缺省再用 `en_US`。

### Generator 的动态 formatter

- `Generator.providers` 是 Provider 实例列表。`add_provider()` 把新 Provider 插入列表头部，再遍历 `dir(provider)`，跳过下划线开头的名称，把所有可调用对象绑定成 Generator 的属性。后加入的 Provider 对同名 formatter 的属性绑定会覆盖先前绑定。
- `format()` 通过 `get_formatter()` 找到动态属性后调用。找不到时抛出带 locale 信息的 `AttributeError`。
- `parse()` 使用正则表达式识别 `{{ formatter }}` 和 `{{ formatter:argument_group }}`。参数组存放在配置中的 `arguments` 字典，解析 token 时将组内键值展开为 formatter 的关键字参数。
- 模块级 `faker.generator.random` 是共享的 `random.Random` 实例。普通 Generator 默认持有这个实例，`seed()` 修改共享状态。第一次调用 `seed_instance()` 时，Generator 改用自己的 `Random` 实例再设种子。进程 fork 后，如果没有固定全局种子，`os.register_at_fork()` 注册的回调会重新播种共享实例，避免子进程产生相同序列。

### Faker 多 locale 代理

- `Faker` 用 `OrderedDict` 保存 `_factory_map`，用 `_locales` 保存 locale 顺序，用 `_factories` 保存内部 Generator 或递归的 Faker。单 locale 直接创建 Generator，多 locale 为每个 locale 递归创建一个 Faker。
- 访问 `fake.some_method` 时，`_map_provider_method()` 会筛出支持该方法的内部 factory，并把结果缓存为 `_cached_<method>_mapping`。只有一个候选时直接调用。没有权重时从第一个 factory 的随机数实例中均匀选择，有权重时调用 `choices_distribution()`。
- `unique` 和 `optional` 是两个独立代理。它们把方法调用转发到同一个 Faker，而不是复制 Provider。

### 抽样和权重算法

- `BaseProvider.random_elements()` 支持普通 Collection 和 `OrderedDict`。普通 `dict` 会被拒绝，以避免哈希种子导致元素顺序不稳定。`OrderedDict` 的键和累计权重会缓存在对象属性中，减少重复转换成本。
- 非唯一抽样进入 `choices_distribution()`。现代 Python 使用 `random.choices()`，单个无权重样本走 `random.choice()` 快路径。兼容路径会先计算累计分布函数，再用 `bisect_right()` 把 `[0, 1)` 的随机数映射到元素。
- 唯一加权抽样进入 `choices_distribution_unique()`。算法每轮重新计算剩余权重的累计分布，选出一个元素后从元素和权重列表移除。没有权重时直接使用 `random.sample()`。
- Provider 的 `__use_weighting__` 由 `Factory` 设置。`random_elements(..., use_weighting=...)` 的显式参数优先，否则沿用该标志。

### 唯一值与可选值

- `UniqueProxy` 用 `_seen` 字典保存记录。键由方法名、位置参数和关键字参数组成，返回值经过 `_make_hashable()` 转换，字典变成排序后的键值元组，列表和元组递归变成元组，集合变成 `frozenset`。
- 每个调用键都以内部 sentinel 初始化。生成到未记录的值后加入集合并返回，最多重试 `_UNIQUE_ATTEMPTS = 1000` 次，仍冲突就抛出 `UniquenessException`。`exclude_types()` 让指定返回类型跳过唯一性记录。
- `OptionalProxy` 只接受 `0 < prob <= 1`，把概率转换成百分比整数后调用 `fake.boolean(chance_of_getting_true=...)`，失败时返回 `None`。

### 其他源码算法

- `DynamicProvider` 在构造时使用 `setattr()` 把 `provider_name` 绑定到 `get_random_value()`，因此元素列表可以在运行时通过 `add_element()` 扩展。
- `faker.utils.checksums` 实现 Luhn 和 Verhoeff 校验。Luhn 从右侧交替加倍并累加数字，Verhoeff 使用乘法表、置换表和逆表逐位计算校验数字。
- `faker.utils.text.slugify()` 在允许 Unicode 时使用 NFKC 规范化，否则使用 NFKD 后转 ASCII 并忽略不可转换字符，随后移除非单词字符并把连续空白或连字符压成一个连字符。
- `faker.decode.unidecode()` 使用源码内置的码点到字符串元组进行逐字符查表。超出表范围的码点被忽略。

## Unicode 和中文示例

`examples_local/ex07_unicode.py` 使用 `zh_CN` 和 `ja_JP` Provider 生成本地化文本，并用中文字符测试 `lexify()`。示例还比较 `slugify()` 保留 Unicode 和转 ASCII 两种模式。

```console
$ python3 -m examples_local.ex07_unicode
zh_name: 王秀梅
zh_address: 山西省石家庄县高港孙街m座 866112
zh_sentence: 公司有关合作商品法律.
zh_lexify: 编码: 丙甲
ja_name: 佐藤 結衣
unicode_slug: 北京-测试-café
ascii_slug: cafe
```

