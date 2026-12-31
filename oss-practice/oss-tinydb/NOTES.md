# TinyDB 入门

TinyDB 是纯 Python 实现的轻量级文档数据库，适合需要在本地存储和查询少量数据的小型应用。文档用 Python 字典表示，无需独立数据库服务器或第三方运行时依赖。

当前版本为 4.9.0。README 提到 Python 3.8+，但 `pyproject.toml` 声明的安装要求是 `>=3.11,<4`。

## 核心概念

- **TinyDB** 是数据库入口，负责管理表和存储。直接调用 `db.insert(...)` 会向默认表插入文档。
- **Table** 是一组文档，支持增删改查。用 `users = db.table("users")` 获取用户表。
- **Query** 用来构造筛选条件。例如，`users.search(Query().age >= 18)` 会查找年龄至少为 18 岁的用户。
- **Storage** 负责读写数据库内容。默认的 `JSONStorage` 将数据保存到 JSON 文件，`MemoryStorage` 只在内存中保存数据，适合练习和测试。

## 第 2 步 · 单条和批量插入

在仓库根目录运行 `python3 -B -m examples_local.ex01_insert`。示例使用 `MemoryStorage`，每次都从空表开始。

`insert()` 返回单个文档 ID，`insert_multiple()` 按插入顺序返回 ID 列表。`all()` 读回默认表中的全部文档。

```text
insert() doc_id: 1
insert_multiple() doc_ids: [2, 3]
all(): [{'name': 'Ada'}, {'name': 'Bob'}, {'name': 'Chen'}]
```

## 第 3 步 · 字段相等查询

在仓库根目录运行 `python3 -B -m examples_local.ex02_query`。示例使用 `MemoryStorage`，用 `Query().name == "Ada"` 筛选同名用户。

`search()` 返回所有匹配文档的列表，`get()` 返回第一条匹配的文档。

```text
search(): [{'name': 'Ada', 'age': 22}, {'name': 'Ada', 'age': 37}]
get(): {'name': 'Ada', 'age': 22}
```

## 第 4 步 · 比较查询与字段存在性

在仓库根目录运行 `python3 -B -m examples_local.ex03_compare`。示例用 `MemoryStorage` 保存四条文档，按 `age = Query().age` 查询并打印匹配的姓名。

```text
age > 30 ['Chen']
age < 30 ['Ada']
age >= 30 ['Bob', 'Chen']
age != 30 ['Ada', 'Chen']
age.exists() ['Ada', 'Bob', 'Chen']
```

Bob 恰好 30 岁，因此匹配 `>= 30`，不匹配 `> 30`。`age.exists()` 只检查字段是否存在。Dana 缺少 `age` 字段，五个条件都不匹配，包括 `age != 30`。

## 第 5 步 · 逻辑组合查询

在仓库根目录运行 `python3 -B -m examples_local.ex04_logic`。示例使用 `MemoryStorage`，查询条件为“年龄至少 30 岁”和“城市为北京”。

- `&`（与）要求两个条件同时成立。
- `|`（或）要求至少一个条件成立。
- `~`（非）对单个条件取反，示例用 `~(user.city == "北京")` 查找城市不是北京的用户。

组合查询时，用括号括起每个比较表达式，例如 `(user.age >= 30) & (user.city == "北京")`。

```text
与 (&) ['Bob']
或 (|) ['Ada', 'Bob', 'Chen']
非 (~) ['Chen', 'Dana']
```

## 第 6 步 · 更新字段

在仓库根目录运行 `python3 -B -m examples_local.ex05_update`。示例使用 `MemoryStorage`。

1. 按条件调用 `db.update({"city": "杭州"}, Query().city == "北京")`，将 Ada 和 Bob 的城市改为杭州。
2. 用插入 Ada 时返回的 ID 调用 `db.update({"age": 23}, doc_ids=[ada_id])`，只将 Ada 的年龄从 22 改为 23。

`update()` 返回已更新的文档 ID 列表。文档中未指定的字段保持原值。

```text
按条件更新的 ID [1, 2]
按 doc_ids 更新的 ID [1]
1 {'name': 'Ada', 'age': 23, 'city': '杭州'}
2 {'name': 'Bob', 'age': 30, 'city': '杭州'}
3 {'name': 'Chen', 'age': 37, 'city': '上海'}
```

## 第 7 步 · 用 tinydb.operations 更新字段

在仓库根目录运行 `python3 -B -m examples_local.ex06_operations`。示例使用 `MemoryStorage`，将六种操作依次传给 `db.update(operation, doc_ids=[doc_id])`，每次更新后读回同一条文档。

- `increment("stock")` 加 1，`decrement("stock")` 减 1。
- `add("stock", 5)` 加 5，`subtract("stock", 3)` 减 3。
- `set("stock", 20)` 将库存设为 20，`delete("stock")` 只删除库存字段，保留文档及其余字段。

```text
初始 {'name': '笔', 'stock': 10}
increment {'name': '笔', 'stock': 11}
decrement {'name': '笔', 'stock': 10}
add {'name': '笔', 'stock': 15}
subtract {'name': '笔', 'stock': 12}
set {'name': '笔', 'stock': 20}
delete {'name': '笔'}
```

## 第 8 步 · 按条件删除与清空表

在仓库根目录运行 `python3 -B -m examples_local.ex07_remove`。示例使用 `MemoryStorage`。

`db.remove(Query().stock == 0)` 删除库存为零的文档，返回被删除的文档 ID 列表。`db.truncate()` 清空默认表中的所有剩余文档。

```text
remove() 删除的 ID [1, 3]
remove() 后 [{'name': '本子', 'stock': 5}]
truncate() 后 []
```

## 第 9 步 · 多表管理

在仓库根目录运行 `python3 -B -m examples_local.ex08_tables`。示例使用 `MemoryStorage`。

- 用 `db.table("users")` 和 `db.table("products")` 获取两张命名表，分别写入用户和商品文档。
- `db.tables()` 返回表名集合。示例用 `sorted()` 排序，让输出顺序固定。
- `db.drop_table("products")` 删除商品表及其文档，用户表的数据保持不变。

```text
删除前的表 ['products', 'users']
users [{'name': 'Ada'}]
products [{'name': '笔', 'stock': 5}]
删除后的表 ['users']
users [{'name': 'Ada'}]
```

## 第 10 步 · 用 upsert 更新或插入

在仓库根目录运行 `python3 -B -m examples_local.ex09_upsert`。示例使用 `MemoryStorage`，按姓名查找用户。

`db.upsert(document, cond)` 会更新所有符合条件的文档。若没有匹配项，则插入 `document`。两种情况都返回文档 ID 列表。

示例先将已有用户 Ada 的年龄从 22 改为 23，再插入新用户 Bob。

```text
初始 [{'name': 'Ada', 'age': 22}]
更新 [1] [{'name': 'Ada', 'age': 23}]
插入 [2] [{'name': 'Ada', 'age': 23}, {'name': 'Bob', 'age': 30}]
```

## 第 11 步 · 列表查询与自定义谓词

在仓库根目录运行 `python3 -B -m examples_local.ex10_contains_any`。示例使用 `MemoryStorage`，用 `skills = Query().skills` 查询技能列表。

- `skills.any(["Python", "SQL"])` 匹配掌握其中至少一项技能的用户。
- `skills.all(["Python", "SQL"])` 匹配同时掌握这两项技能的用户，允许有其他技能。
- `skills.test(has_at_least, 2)` 将技能列表和参数 `2` 传给自定义函数 `has_at_least`，用 `len(skills) >= 2` 判断用户是否掌握至少两项技能，种类不限。

```text
any ['Ada', 'Bob']
all ['Ada']
test ['Ada', 'Chen']
```

## 第 12 步 · 嵌套字段与 fragment 查询

在仓库根目录运行 `python3 -B -m examples_local.ex11_nested`。示例使用 `MemoryStorage`。

- `Query().profile.city == "北京"` 查询嵌套字典 `profile` 中的 `city` 字段，匹配 Ada 和 Bob。
- `Query().profile.fragment({"city": "北京", "role": "开发"})` 要求 `profile` 同时包含这两个键值对。只有 Ada 匹配，她的额外字段 `age` 不影响结果。

```text
嵌套字段 ['Ada', 'Bob']
fragment ['Ada']
```

## 第 13 步 · JSONStorage 文件读写

`tinydb/storages.py` 中的 `JSONStorage` 将整个数据库保存在一个 JSON 文件里。

1. 打开文件时，默认使用 `r+` 读写模式。文件不存在时先用 `touch()` 创建，指定 `create_dirs=True` 还会创建缺失的父目录。
2. `read()` 用 `seek()` 移到文件末尾，通过 `tell()` 判断文件是否为空。空文件返回 `None`，否则回到开头用 `json.load()` 解析整个文件。
3. `write()` 回到文件开头，用 `json.dumps()` 序列化整个数据库并覆盖写入。随后调用 `flush()` 和 `os.fsync()` 同步数据，最后用 `truncate()` 清除新内容变短时残留的旧数据。
4. 退出 `with TinyDB(...)` 时，`close()` 关闭文件句柄。

在仓库根目录运行 `python3 -B -m examples_local.ex12_json_storage`。示例打印文件原文，再以只读模式重新打开数据库，按 ID 读回文档并验证内容。退出 `TemporaryDirectory` 时自动清理文件和目录。

```text
JSON 文件内容 {"_default": {"1": {"name": "Ada", "city": "北京"}}}
重新打开后读回 {'name': 'Ada', 'city': '北京'}
```

其中 `_default` 是默认表名，文档 ID `1` 在 JSON 中保存为字符串键 `"1"`。

## 第 14 步 · 统计文档与判断是否有匹配项

在仓库根目录运行 `python3 -B -m examples_local.ex13_count_contains`。示例使用 `MemoryStorage`，按城市查询用户。

- `len(db)` 返回默认表中的文档总数。
- `db.count(condition)` 返回符合条件的文档数量。
- `db.contains(condition)` 在至少有一条文档符合条件时返回 `True`，否则返回 `False`。

```text
len(db) 3
北京 count() 2
北京 contains() True
杭州 count() 0
杭州 contains() False
```

## 第 16 步 · 边界测试

运行 `python3 -B tests_local.py -v`，原有的基本流程测试和新增的 4 个边界测试均通过。每个测试使用独立的 `MemoryStorage`。

- 空库中调用 `search()` 返回空列表 `[]`。
- 按条件或文档 ID 调用 `get()`，找不到文档时均返回 `None`。
- 按相同姓名连续调用两次 `upsert()`，第一次插入，第二次更新年龄。两次返回相同的 ID 列表，表中只有一条文档。
- 文档缺少 `age` 字段时，`Query().age == 22` 和 `Query().age.exists()` 都不会匹配该文档，也不会抛出异常。

## 第 17 步 · 总结与选型

TinyDB 和 Python 标准库的 `sqlite3` 都能在本地运行，无需独立数据库服务器。

- **TinyDB** 适合由单个进程管理少量数据、写入不频繁的个人工具和原型。可以直接用 Python 字典保存嵌套文档，用 `Query` 筛选字段。默认的 `JSONStorage` 即使只改一个字段也会重写整个文件，数据越多，写入开销越大。
- **`sqlite3`** 适合需要索引、跨表关联、唯一约束或事务的应用。使用时需要设计表结构并编写 SQL，但可以让数据库保证多次写入一起提交或一起回滚。

例如，个人用品清单可以用 TinyDB。若每次出库都要同时扣减库存并新增一条流水，而且任何一步失败都要撤销整次操作，就适合用 `sqlite3` 的事务。
