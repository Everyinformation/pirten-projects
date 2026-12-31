# pw.py 本地密码工具

`pw.py` 可以生成随机密码和易记口令、估算密码强度，也可以演示如何加密保存本地条目。所有操作都在本机完成，只使用 Python 标准库，无需安装第三方包。已在 Python 3.12.3 上验证。

> **保险箱仅供演示，非生产用途。** 自定义加密方案未经安全审计，请只用虚构数据试验。

## 快速开始

在 `pw.py` 所在目录运行以下命令。生成命令会把结果以明文写到标准输出。最后一条命令通过管道把新口令直接交给评估器，终端只显示评估结果。

```bash
python3 pw.py --help
python3 pw.py
python3 pw.py --passphrase
python3 pw.py --passphrase | python3 pw.py --check
```

## 随机密码

默认使用 `secrets.choice` 生成 20 位密码，包含 ASCII 小写字母、大写字母、数字和标点符号。每类启用的字符至少出现一次。

```bash
python3 pw.py --length 32
python3 pw.py -l 24 --no-symbols
```

用 `-l` 或 `--length` 指定长度。用 `--no-lower`、`--no-upper`、`--no-digits`、`--no-symbols` 分别排除对应类别。至少保留一类，长度不能小于启用的类别数。

## 易记口令

`--passphrase` 从内置的 1,024 个四字母英文单词中独立随机抽取，允许重复。默认抽取 8 个词，用短横线连接。

```bash
python3 pw.py --passphrase --words 10 --separator "_"
python3 pw.py --passphrase -w 8 -s " "
python3 pw.py --passphrase -w 8 -s ""
```

词数必须为正整数。分隔符可以为空，也可以使用不含小写英文字母的可打印字符。空分隔符会把单词直接拼接。

## 强度评估

运行 `python3 pw.py --check` 后按提示输入密码，终端会隐藏输入。通过管道使用时，程序读取标准输入的第一行。评估结果包含等级、估算熵和计算假设，判为弱时还会说明原因。

| 输入 | 估算方法 |
| --- | --- |
| 普通密码 | 长度 × log₂(估计的字符集大小) |
| 识别出的内置词表口令 | 词数 × 10 bits，固定分隔符不计入熵 |

低于 50 bits 评为弱，50 至不足 80 bits 评为中等，达到 80 bits 评为强。命中常见弱密码、简单变体、重复片段或连续序列会直接评为弱。

熵估算假设每次选择独立且等概率。默认随机抽取 8 个词对应 80 bits。人选的词可能有关联，内置规则也无法识别所有常见模式，实际强度可能低于估算值。

## 本地保险箱演示

以下三条命令使用同一个演示文件。首次写入时，按提示输入并确认新主密码，再输入虚构的条目值。再次写入同名条目会更新原值。

```bash
python3 pw.py --vault-file ./demo.vault --vault-set sample
python3 pw.py --vault-file ./demo.vault --vault-list
python3 pw.py --vault-file ./demo.vault --vault-get sample
```

- 省略 `--vault-file` 时使用 `~/.pw-vault`。条目名会出现在命令行中，主密码和条目值通过隐藏输入读取。
- `--vault-list` 仅列出条目名。**`--vault-get` 会把条目值明文写到标准输出**，请留意终端录屏和日志。
- 使用非交互输入时，第一行是主密码。`--vault-set` 还会读取第二行作为条目值，首次创建时也无需重复输入主密码。

程序使用带随机盐的 PBKDF2-HMAC-SHA512 派生加密密钥和认证密钥。每次保存时，使用新的随机数和 SHAKE256 生成密钥流，通过异或加密条目名和值。读取时先验证 HMAC-SHA256，再解密。主密码错误或文件损坏时会拒绝读取和更新。

保险箱没有主密码找回功能，也没有跨进程写锁。请避免同时写入同一文件。

## 运行测试

```bash
python3 -m unittest -v test_pw.py
```

`test_pw.py` 包含单元测试和命令行测试，覆盖 15 种非空字符集组合、口令词表与分隔符、熵和评级边界、弱密码检测、保险箱存取与异常处理。保险箱测试使用临时目录和虚构数据，不读写默认保险箱。全部通过时，输出末尾显示 `OK`。
