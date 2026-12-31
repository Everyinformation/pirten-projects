# CacheLib 学习笔记

## 解决什么问题

CacheLib 从 Werkzeug 中独立出来，为多种存储后端提供统一的 Python 键值缓存接口。应用可以把耗时的计算或查询结果按键暂存，在有效期内直接复用。比如，单进程开发时用 `SimpleCache`，需要多个进程共享缓存时可换用 `RedisCache`，业务代码仍沿用 `get`、`set`、`delete` 等方法。

## 公开 API

[README](README.md) 介绍了 13 个存储后端。[包入口](src/cachelib/__init__.py) 的 `__all__` 还包含 `BaseCache` 和 `NullCache`，共 15 个类，均可从 `cachelib` 直接导入。

| 类 | 用途与特点 |
| --- | --- |
| `BaseCache` | 定义通用接口，提供超时处理、批量操作和计数的默认实现。 |
| `NullCache` | 不保存数据，读取始终未命中，适合测试或临时关闭缓存。 |
| `SimpleCache` | 单进程内存缓存，同一实例可供多个线程使用。默认清理阈值为 500 项。 |
| `FileSystemCache` | 将缓存写入文件。必须指定专用目录 `cache_dir`，清理时可能删除目录内的其他文件。 |
| `RedisCache` | 通过服务器地址或已有客户端使用 Redis。 |
| `RedisSentinelCache` | 通过 Redis Sentinel 发现节点，向主节点写入，从副本读取。 |
| `RedisClusterCache` | 通过集群节点、URL 或已有客户端使用 Redis Cluster。 |
| `ValkeyCache` | 使用 Valkey，与 Redis 系列共用缓存操作的基础实现。 |
| `MemcachedCache` | 使用 Memcached，支持多种客户端库。 |
| `SASLMemcachedCache` | 在 Memcached 上支持 SASL 认证。 |
| `SpreadSASLMemcachedCache` | 将序列化后的大值分块存到多个键，读取时重组。 |
| `MongoDbCache` | 将条目存入 MongoDB 集合，通过 TTL 索引清理过期文档。 |
| `DynamoDbCache` | 将条目存入 DynamoDB 表，可用过期时间字段配置 TTL。 |
| `GoogleCloudStorageCache` | 将条目存为存储桶中的对象，原样保存字节串，其他值默认用 JSON 编码。 |
| `UWSGICache` | 使用 uWSGI 提供的缓存实例。 |

### 通用方法

按 [BaseCache](src/cachelib/base.py) 的接口整理。键为字符串，`timeout` 可传整数秒或 `datetime.timedelta`。`None` 表示沿用实例的 `default_timeout`（默认 300 秒），`0` 表示不按时间过期，条目仍可能因容量限制被淘汰。

| 调用 | 语义 |
| --- | --- |
| `get(key)` | 返回缓存值，未命中或已过期时返回 `None`。 |
| `has(key)` | 检查键是否存在，返回布尔值。 |
| `set(key, value, timeout=None)` | 写入或覆盖值。 |
| `add(key, value, timeout=None)` | 仅在键不存在时写入，已有键时返回 `False`。 |
| `delete(key)` | 删除单个键。键原本就不存在时，返回值因后端而异。 |
| `get_many(*keys)` | 按传入顺序返回值列表，未命中的位置为 `None`。 |
| `get_dict(*keys)` | 返回键到值的字典，未命中的键对应 `None`。 |
| `set_many(mapping, timeout=None)` | 批量写入，返回成功写入的键列表。 |
| `delete_many(*keys)` | 返回成功删除的键列表，原本不存在的键也算成功。 |
| `clear()` | 清空缓存，实际范围取决于后端。 |
| `inc(key, delta=1)`、`dec(key, delta=1)` | 增加或减少计数，返回新值。缺失时从 0 起算，原子性取决于后端。 |

### 后端差异

- Redis 系列和 Valkey 另有 `unlink(*keys)`，从键空间移除键，异步释放内存。
- Memcached 系列的 `import_preferred_memcache_lib(...)` 用于选择并初始化客户端。`SpreadSASLMemcachedCache` 的 `set` 和 `get` 可配对传入 `chunk=False` 来关闭分块。
- 使用 `clear()` 前要确认清理范围。即使设置了 `key_prefix`，Memcached 仍会清空整个服务的缓存，MongoDB 和 DynamoDB 也会分别清空整个集合和整张表中的数据。

## 示例 01：SimpleCache 基本用法

[ex01_basic.py](examples_local/ex01_basic.py) 从本项目的 `src` 目录导入 `SimpleCache`。示例先用 `set` 写入键 `message`，再用 `get` 读回原值。调用 `delete` 后，再次读取同一个键会得到 `None`，表示缓存未命中。

在项目根目录运行 `python3 -B examples_local/ex01_basic.py`，实际输出如下。

```text
写入成功 True
读取结果 Hello, CacheLib!
删除成功 True
删除后读取 None
```

## 示例 02：SimpleCache 批量操作与超时设置

[ex02_more.py](examples_local/ex02_more.py) 将 `default_timeout` 设为 60 秒，再用 `set_many(..., timeout=0)` 写入 `apple` 和 `pear`。这两个条目不按时间过期，仍可用 `delete_many` 主动删除。

`get_many(*keys)` 按查询顺序返回列表，所以先查的 `pear` 排在第一位，未写入的 `orange` 在第二位保留 `None`。`get_dict(*keys)` 则直接列出每个键对应的值。

在项目根目录运行 `python3 -B examples_local/ex02_more.py`，实际输出如下。

```text
写入的键 ['apple', 'pear']
按顺序读取 [5, None, 3]
按键读取 {'pear': 5, 'orange': None, 'apple': 3}
删除的键 ['apple', 'pear']
删除后读取 {'pear': None, 'orange': None, 'apple': None}
```

## 示例 03：SimpleCache 边界情况

[ex03_edge.py](examples_local/ex03_edge.py) 演示了以下行为。

- `SimpleCache` 接受空字符串键，也接受含中文、斜杠和空格的键。用 `repr()` 打印空字符串值时，可以看到 `''`。
- 缓存的值为 `None` 和键不存在时，`get()` 都返回 `None`。在 `SimpleCache` 中，前者的 `has()` 返回 `True`，后者返回 `False`。
- 用字符串 `timeout="60"` 尝试覆盖已有值时，`set()` 抛出 `TypeError`，原值 `12` 保留。要设置 60 秒的有效期，可以传入整数 `timeout=60`。

在项目根目录运行 `python3 -B examples_local/ex03_edge.py`，实际输出如下。

```text
空键对应的值 ''
特殊字符键 {'商品/绿茶 50g': 12}
cached_none  get=None  has=True
missing  get=None  has=False
无效超时参数 TypeError timeout must be an int or datetime.timedelta, got 'str'
尝试覆盖后读取 12
```

## 示例 04：缓存商品页的库存查询

[ex04_real.py](examples_local/ex04_real.py) 用字典模拟库存表，用 `SimpleCache` 将每种商品的库存缓存 60 秒。商品页先查缓存，未命中时才读取库存表并缓存结果。商品售罄后，应用先将表中库存更新为 0，再用 `delete` 删除该商品的缓存，让下次查询立即读到新库存。

在项目根目录运行 `python3 -B examples_local/ex04_real.py`，实际输出如下。

```text
绿茶 50g 剩余 12 件，累计读取库存表 1 次
绿茶 50g 剩余 12 件，累计读取库存表 1 次
商品售罄，更新库存并删除对应缓存
绿茶 50g 剩余 0 件，累计读取库存表 2 次
绿茶 50g 剩余 0 件，累计读取库存表 2 次
```

四次查询只读取了两次库存表。这里用 `quantity is None` 判断缓存未命中，因此最后一次查询能直接复用缓存中的库存值 `0`。

## 示例 05：用标准库汇总 CSV 销量并缓存结果

[ex05_compose.py](examples_local/ex05_compose.py) 用 `hashlib.sha256` 计算模拟 CSV 文本的摘要，作为缓存键的一部分。缓存未命中时，`csv.DictReader` 从 `io.StringIO` 逐行读取数据，`collections.Counter` 按商品累加销量，`SimpleCache` 将汇总结果缓存 60 秒。

在项目根目录运行 `python3 -B examples_local/ex05_compose.py`，实际输出如下。

```text
缓存未命中，解析 CSV
{'绿茶': 7, '红茶': 2}
命中缓存，复用汇总结果
{'绿茶': 7, '红茶': 2}
新增一笔红茶销量
缓存未命中，解析 CSV
{'绿茶': 7, '红茶': 7}
```

第二次查询的输入相同，直接复用了缓存。追加 5 件红茶的销售记录后，文本摘要随之改变，第三次查询用新键重新汇总，红茶销量从 2 件变为 7 件。

## 示例 06：清理阈值与不同的有效期

[ex06_options.py](examples_local/ex06_options.py) 将 `SimpleCache` 的清理阈值设为 `threshold=2`，用 `default_timeout=timedelta(minutes=10)` 设置默认有效期。商品名和分类沿用默认值，库存和价格通过 `set` 的 `timeout` 参数分别设为 1 分钟和 5 分钟。

在项目根目录运行 `python3 -B examples_local/ex06_options.py`，实际输出如下。

```text
默认有效期（秒） 600
第三次写入后 {'商品名': '绿茶', '库存': 12, '价格': 25}
第四次写入后 {'商品名': '绿茶', '库存': None, '价格': 25, '分类': '茶叶'}
```

为什么阈值是 2，却能同时读到 3 项？当前版本的 `SimpleCache` 在写入前检查已有条目数，只有超过阈值才清理。第三次写入前恰好有 2 项，因此全部保留。第四次写入前有 3 项，都还没过期，缓存先淘汰最早到期的库存，再写入分类。此时查询库存得到 `None`。

## 示例 07：中文词条与 Unicode 规范化

[ex07_unicode.py](examples_local/ex07_unicode.py) 用 `SimpleCache` 缓存带中文和表情符号的词条，再用拼音反查汉字。拼音 `chá` 的末尾既可以写成单个 `á`（U+00E1），也可以写成 `a`（U+0061）加组合锐音符（U+0301）。

在项目根目录运行 `python3 -B examples_local/ex07_unicode.py`，实际输出如下。

```text
中文和表情符号 茶的读音是 chá
两种拼写的码点数 3 4
直接查询分解形式 None
统一为 NFC 后查询 茶 🍵
```

`SimpleCache` 直接用 Python 字符串作为字典键。示例写入时用 `pinyin_key()` 将拼音规范化为 NFC。第一次反查直接拼接分解形式，码点序列与存入的键不同，返回 `None`。第二次反查也调用 `pinyin_key()`，得到相同的键，成功读出 `茶 🍵`。

## 常见坑

| 修改示例时可能遇到的情况 | 原因与处理 |
| --- | --- |
| 新建缓存实例后读不到原值（示例 01、04） | 每个 `SimpleCache` 实例都有独立的内存字典。需要共享缓存的调用应复用同一个实例。 |
| 把键列表传给 `get_many` 时出现 `TypeError`（示例 02） | `get_many` 接收多个位置参数。若 `keys` 是列表，用 `cache.get_many(*keys)` 展开，直接传列表会把整个列表当作一个键。 |
| 库存为 0 时反复查询库存表（示例 03、04） | `if not quantity` 会把 0 当作未命中。库存只存整数时用 `quantity is None`。若允许缓存 `None`，可用 `SimpleCache.has(key)` 判断键是否存在。 |
| 销量没变，汇总却重新计算（示例 05） | 摘要取自完整 CSV 文本，换行方式或行序变化也会改变缓存键。如果业务上允许忽略这些差异，应先统一输入格式再计算摘要。 |
| 条目还没到期就读不到了（示例 02、06） | `timeout` 控制按时间过期，`threshold` 控制何时清理。即使设了 `timeout=0`，超限时也可能被淘汰。读取未命中时应能从原始数据恢复。 |
| 看起来相同的拼音却查不到（示例 07） | 写入、查询和删除都应使用同一个 `pinyin_key()` 构造键。NFC 保留声调差异，`chá` 和 `cha` 仍是两个键。 |

## 内部实现

以下按本地源码 `0.17.3.dev` 梳理。示例 01 至 07 都使用 `SimpleCache`，可以从一次写入开始，沿着键、值和到期时间追踪它的行为。

### BaseCache 如何复用单键操作

[BaseCache](src/cachelib/base.py) 负责转换超时参数，并用单键方法组合出批量操作。具体后端实现存取逻辑，也可以覆盖这些批量方法。

- `get_many` 逐个调用 `self.get`，列表保留查询顺序和重复键。`get_dict` 用 `zip` 配对键和值，再构造字典，重复键只保留一项。
- `set_many` 遍历映射，收集写入成功的键。`delete_many` 逐个删除，若 `delete` 返回假值，再用 `has` 确认。键已经不存在就算成功。若仍有失败的键且 `ignore_delete_many_errors=False`，循环结束后抛出 `RuntimeError`。

### SimpleCache 如何存取一条记录

[每个实例](src/cachelib/simple.py#L33-L44) 持有一个字典和一把 `threading.RLock` 可重入锁。字典中的每个值都是二元组，保存到期时间和序列化后的数据。

```python
self._cache[key] = (expires, self.serializer.dumps(value))
```

1. **计算到期时间。** [基类](src/cachelib/base.py#L33-L69) 将 `None` 解析为默认有效期，将 `timedelta` 向上取整到秒。[SimpleCache](src/cachelib/simple.py#L71-L93) 把正秒数转换成 `int(time()) + 秒数`，保留 `0` 表示不按时间过期。换算后的秒数若小于 0，条目写入后就已失效。
2. **写入。** `set` 先调用 `_prune()`，再由 [SimpleSerializer](src/cachelib/serializers.py) 用 `pickle` 将值编码为字节串。因此，写入列表后再修改原列表，缓存里仍是写入时的内容。
3. **读取。** `get` 先查字典，仅当 `expires == 0` 或 `expires > time()` 时才反序列化。`has` 只检查键和时间，因此能区分示例 03 中的已缓存 `None` 和缺失键。读取过期条目会返回未命中，条目仍可能留在字典里，后续 `add` 可以替换它。

[计数操作](src/cachelib/simple.py#L126-L132) 在同一把锁内调用[基类的读、改、写逻辑](src/cachelib/base.py#L207-L231)。可重入锁允许同一线程在 `inc` 或 `dec` 内再次进入 `get` 和 `set`，其他线程无法在这次更新中途改写同一实例。写回时没有传入 `timeout`，所以计数器的有效期会重置为实例默认值。批量方法逐键加锁，整批操作没有原子性保证。

### 清理阈值和淘汰顺序

[`_prune()`](src/cachelib/simple.py#L46-L69) 在 `set` 和 `add` 写入前检查 `len(_cache) > _threshold`。超过阈值时，先扫描字典，收集并删除所有满足 `expires < now` 的键。如果仍超限，再按到期时间升序排序，逐项移除直到数量回落到阈值。读取不会改变排序依据。

示例 06 运行时使用系统时钟。为便于推算，下表假设四次写入都发生在时间戳 1000 秒，展示库存为何先被淘汰。

| 写入操作 | 写入前的清理 | 写入后的键及到期时间（秒） |
| --- | --- | --- |
| 商品名 | 已有 0 项，跳过 | 商品名 1600 |
| 库存 | 已有 1 项，跳过 | 商品名 1600、库存 1060 |
| 价格 | 已有 2 项，跳过 | 商品名 1600、库存 1060、价格 1300 |
| 分类 | 已有 3 项，移除最早到期的库存 | 商品名 1600、价格 1300、分类 1600 |

**两个零值的含义不同。** 当前版本将 `threshold=0` 回退为 500。设置 `timeout=0` 时，读取逻辑把条目视作有效，但超限扫描直接比较 `expires < now`，因此也会清掉时间戳为 0 的条目。

设缓存有 `n` 项。忽略序列化和锁等待，字典单键查找与普通写入平均为 `O(1)`。超限扫描为 `O(n)`，若还需排序，最坏时间为 `O(n log n)`，额外空间为 `O(n)`。

### FileSystemCache 如何组织文件

[文件后端](src/cachelib/file.py#L206-L304) 将字符串键编码为 UTF-8，默认用 SHA-256 的十六进制摘要作为文件名。每条记录对应一个文件，前 4 字节用 `struct.pack("I", ...)` 存放到期时间，后面是默认用 `pickle` 写入的值。`has` 只读文件头，`get` 检查有效期后才读取值。

写入时先在缓存目录创建临时文件，写完并关闭后用 `os.replace` 替换目标文件，避免读者看到只写了一部分的内容。[文件计数和清理逻辑](src/cachelib/file.py#L83-L187) 使用专门的计数条目，遍历目录时跳过它和临时文件。此后端的 `threshold=0` 会关闭计数和阈值清理。

### 其他后端如何实现相同操作

| 后端 | 关键数据结构与算法 |
| --- | --- |
| [Redis 和 Valkey](src/cachelib/redis_base.py) | 批量读取用 `MGET`，批量写入用非事务管道。[序列化器](src/cachelib/serializers.py#L60-L89) 将普通整数编码为 ASCII，便于服务端直接增减计数。其他值用 `!` 标记后接 pickle 数据。 |
| [SpreadSASLMemcachedCache](src/cachelib/memcached.py#L467-L532) | 将字节串按 `chunksize` 切成 `key.0`、`key.1` 等分块。读取时按编号拼接连续分块，再反序列化。覆盖写入较小的值时会删除多余的旧分块。 |
| [MongoDB](src/cachelib/mongodb.py#L80-L124) 和 [DynamoDB](src/cachelib/dynamodb.py#L130-L161) | 分别用日期时间和整数秒时间戳记录到期时间。读取时主动检查该字段，即使数据库尚未清除过期记录，查询也会返回未命中。 |
| [Google Cloud Storage](src/cachelib/googlecloudstorage.py#L146-L236) | 对象的 `custom_time` 记录到期时间。下载和清理过期对象时用 `if_generation_match` 校验版本，避免读到或误删并发写入的新版本。 |

## 本地测试与示例运行汇总

使用 Python 3.12.3 在项目根目录离线运行，已确认所有 CacheLib 模块均从本项目的 `src/cachelib` 导入。

| 运行范围 | 结果 |
| --- | --- |
| [test_local.py](test_local.py) | 33 项全部通过，0 失败、0 错误、0 跳过。其中 `SimpleCache` 基本用法、边界与错误处理共 26 项，销量汇总 3 项，缓存选项 2 项，Unicode 2 项。 |
| `examples_local/*.py` | 示例 01 至 07 全部正常退出，7 个脚本的标准输出均与上文记录逐字一致。 |

示例 03 捕获并打印了无效超时参数触发的 `TypeError`，随后确认原值仍为 `12`，符合预期。本次没有需要修复的失败项。

复跑命令如下。

```bash
python3 -B -m unittest discover -v
for script in examples_local/*.py; do
    python3 -B "$script"
done
```

## 总结与适用场景

CacheLib 适合缓存**经常重复读取、生成成本较高、丢失后能重新计算或查询**的结果。典型流程是先用 `get` 查缓存，未命中时读取原始数据或执行计算，再用 `set` 保存结果。设计时要先确定哪些请求可以共用结果，以及数据变化后如何让旧结果失效。

- [商品库存查询](examples_local/ex04_real.py) 用商品编号组成稳定的键，更新库存后主动删除对应条目。四次页面查询只读了两次库存表。商品页可以复用查询结果，下单扣减库存时仍应由库存系统核验并执行更新。
- [CSV 销量汇总](examples_local/ex05_compose.py) 用输入内容的摘要组成键。相同文本复用汇总，内容变化后重新计算。命中时仍需遍历文本计算摘要，处理大文件时可比较这部分开销和重新解析、汇总的成本。

### 如何选择后端

| 使用场景 | 可选后端 | 选择时要考虑的限制 |
| --- | --- | --- |
| 单进程脚本、开发调试或短期复用计算结果 | `SimpleCache` | 同一实例内共享，进程退出后内容丢失。 |
| 本机脚本多次运行，想复用上次生成的结果 | `FileSystemCache` | 复用同一个专用目录，预留磁盘空间，并确保只有可信程序能写入缓存文件。 |
| 多个工作进程或多台主机需要共享结果 | `RedisCache`、`ValkeyCache`、`MemcachedCache` | 需要相应服务和客户端。共享存储时要明确键前缀、清理范围和服务不可用时的处理方式。 |
| 测试缓存始终未命中时的业务逻辑 | `NullCache` | 每次读取都要回到原始数据源。验证缓存命中和过期行为时可换用 `SimpleCache`。 |

如果输入很少重复，或读取原始数据比构造键、序列化和访问缓存更快，缓存带来的收益就很有限。可像库存示例一样先统计实际减少了多少次数据源读取，再测量总耗时。
