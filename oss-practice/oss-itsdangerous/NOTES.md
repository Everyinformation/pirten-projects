# Serializer 如何派生密钥、签名和验签

阅读版本为 ItsDangerous `2.3.0.dev`（`672971d`）。

从 [`Serializer.dumps()`](src/itsdangerous/serializer.py#L309) 往下读，可以看到三层分工。
`Serializer` 把对象转成字节，`Signer` 派生签名密钥并拼接令牌，
`HMACAlgorithm` 用派生出的密钥计算消息认证码（MAC）。签名能检测内容是否被改动，数据本身仍然可见。

## Signer 与 Serializer 怎么选

**需要保留原始字节时用 `Signer`，需要从令牌还原 Python 对象时用 `Serializer`。**
例如，已有一段格式固定的 JSON 文本，用 `Signer` 可以保留其中的空格和换行。
如果手里是字典，可以直接交给 `Serializer`，由它负责 JSON 编解码。

| 对比项 | [`Signer`](src/itsdangerous/signer.py#L76) | [`Serializer`](src/itsdangerous/serializer.py#L40) |
| --- | --- | --- |
| 签发 | `sign(value)` 接收 `str` 或 `bytes`，文本按 UTF-8 编码 | `dumps(obj)` 接收底层序列化器支持的对象，默认使用 JSON |
| 令牌类型 | `bytes` | 默认是 `str`，使用二进制序列化器时是 `bytes` |
| 验签 | `unsign(token)` 返回原始字节，`validate(token)` 只返回布尔值 | `loads(token)` 先验签，再反序列化并返回对象 |
| 失败处理 | `unsign()` 验签失败抛出 `BadSignature` | 验签失败抛出 `BadSignature`，验签通过但载荷无法解析时抛出 `BadPayload` |
| 默认 `salt` | `b"itsdangerous.Signer"` | `b"itsdangerous"` |

### 用同一个令牌对比返回值

```python
from secrets import token_bytes

from itsdangerous import Serializer
from itsdangerous import Signer

key = token_bytes(32)
s = Serializer(key)
signer = s.make_signer()  # 沿用序列化器的盐和签名配置
token = s.dumps({"user_id": 42})

assert signer.unsign(token) == b'{"user_id": 42}'
assert s.loads(token) == {"user_id": 42}
assert signer.sign(b'{"user_id": 42}') == token.encode("utf-8")
assert not Signer(key).validate(token)  # 直接创建的 Signer 默认使用另一种盐
```

这里能得到相同的签名，是因为签名配置和载荷字节完全一致。
即使两个 JSON 文本解析成相同的字典，冒号后少一个空格也会改变签名。

## 1. 从主密钥到签名密钥

[`make_signer()`](src/itsdangerous/serializer.py#L278) 把密钥列表、`salt` 和
`signer_kwargs` 传给签名器。主密钥应使用保密的随机字节。
`salt` 可以公开，用于区分用途，例如邮件确认用 `email-confirm`，密码重置用 `password-reset`。
在默认配置下，同一把主密钥配合这两个盐会派生出不同的签名密钥。

运行 `PYTHONPATH=src python3 salt_experiment.py` 可以复现[用途隔离实验](salt_experiment.py)。
实验使用不带时间戳的 `URLSafeSerializer`，固定主密钥和数据，只改变 `salt`。
两个令牌的编码载荷相同，签名不同。两种用途各自验签都能还原原始数据，交叉验签都抛出 `BadSignature`。
签发端可以在 `dumps()` 时指定盐，验签端应按业务用途固定对应的盐，避免让请求方选择。

[`Signer.derive_key()`](src/itsdangerous/signer.py#L182) 支持四种模式。
下表中 `K` 是主密钥，`S` 是盐，`H` 是 `digest_method` 指定的摘要函数，`+` 表示字节拼接。

| `key_derivation` | 派生出的签名密钥 |
| --- | --- |
| `django-concat`（默认） | `H(S + b"signer" + K)` |
| `concat` | `H(S + K)` |
| `hmac` | `HMAC_H(key=K, message=S)` |
| `none` | 直接使用 `K`，盐不参与派生 |

这里的 `none` 只跳过派生步骤，后续仍会签名。另一个容易混淆的配置是
[`NoneAlgorithm()`](src/itsdangerous/signer.py#L31)，它返回空签名，不提供完整性保护。

## 2. 签名覆盖哪些字节

以 `Serializer.dumps([42])` 为例，默认 JSON 序列化得到 `b"[42]"`。
[`Signer.get_signature()`](src/itsdangerous/signer.py#L215) 取得派生密钥后，
调用 [`HMACAlgorithm.get_signature()`](src/itsdangerous/signer.py#L62) 计算签名。
当前版本默认使用 SHA-1，完整流程可以写成以下伪代码。

```text
signing_key = SHA1(salt + b"signer" + secret_key)
mac         = HMAC_SHA1(key=signing_key, message=b"[42]")
token       = b"[42]." + urlsafe_b64encode(mac).rstrip(b"=")
```

在默认配置下，`signer_kwargs` 中的 `digest_method` 同时决定密钥派生和消息认证使用的摘要函数。
如果选择 `key_derivation="hmac"`，两次 HMAC 的输入不同，第一次处理盐，第二次处理消息。

在 [example.py](example.py) 中，`URLSafeTimedSerializer` 先对载荷做 URL 安全编码，
再由 [`TimestampSigner.sign()`](src/itsdangerous/timed.py#L45) 对
`编码后的载荷.时间戳` 整体签名。因此，保留原时间戳和签名、只把用户 ID 从 42 改成 99，也会验签失败。

### 分隔符与签名串格式

[`Signer`](src/itsdangerous/signer.py#L129) 的分隔符参数叫 `sep`，默认为 `b"."`。
使用序列化器时，可以通过 `signer_kwargs={"sep": "~"}` 自定义。签发和验签双方要使用相同的分隔符。
选择单字符分隔符时，库会拒绝 URL 安全 Base64 字符表中的英文字母、数字和 `-`、`_`、`=`。

| 签名器 | 默认格式 | 签名覆盖的内容 |
| --- | --- | --- |
| `Signer` | `载荷.签名` | 载荷 |
| `TimestampSigner` | `载荷.时间戳.签名` | 载荷、第一个分隔符和时间戳 |

运行 `PYTHONPATH=src python3 separator_experiment.py` 查看[逐段解析实验](separator_experiment.py)，
加上 `--sep '~'` 可观察分隔符的变化。时间戳是 Unix 秒数转成大端字节后再做 URL 安全 Base64 编码的结果。
签名段用同样的编码表示原始 MAC，两段都省略末尾的 `=`。

解析带时间戳的令牌时使用 `token.rsplit(sep, 2)`，从右侧拆出签名和时间戳。
[压缩过的 URL 安全载荷](src/itsdangerous/url_safe.py#L55) 自带一个前导点，换用其他分隔符后也会保留。
实验先调用 `loads()` 验签，再解析并核对数据和签发时间。仅拆分和解码无法确认数据可信。

## 3. 验签与旧令牌兼容

1. [`Serializer.loads()`](src/itsdangerous/serializer.py#L328) 先调用签名器的 `unsign()`。
   签名器从最右侧的分隔符拆出签名，解码后重新计算 MAC，用
   [`hmac.compare_digest()`](src/itsdangerous/signer.py#L24) 比较原始字节。
2. **密钥轮换**时，传入的密钥按从旧到新排列。签发只用最后一把，主签名器
   [验签时从新到旧尝试](src/itsdangerous/signer.py#L236)，因此过渡期内仍能读取旧令牌。
3. **更换签名配置**时，[`iter_unsigners()`](src/itsdangerous/serializer.py#L287)
   会在主签名器验签失败后尝试显式配置的 `fallback_signers`。备用配置只参与验签。
4. 全部验签失败会抛出 `BadSignature`。验签成功后才调用 `load_payload()` 还原对象，
   解析失败会抛出 `BadPayload`。带时间戳的版本还会检查指定的 `max_age`，
   [令牌过期时直接抛出 `SignatureExpired`](src/itsdangerous/timed.py#L213)。

### 如何区分签名异常

在 [`exc.py`](src/itsdangerous/exc.py#L22) 中，`BadTimeSignature` 继承 `BadSignature`，
`SignatureExpired` 又继承 `BadTimeSignature`。
Python 只执行第一个匹配的 `except`，所以要先捕获 `SignatureExpired`，再捕获
`BadTimeSignature`，最后捕获 `BadSignature`。如果只需统一拒绝这三类错误，捕获
`BadSignature` 即可。

| 异常 | 触发条件 | 处理方式 |
| --- | --- | --- |
| [`BadSignature`](src/itsdangerous/signer.py#L244) | 缺少分隔符、普通签名不匹配等 | 拒绝令牌。`payload` 可能为空或已被修改 |
| [`BadTimeSignature`](src/itsdangerous/timed.py#L102) | 时间戳缺失、格式错误，或带时间戳的令牌验签失败 | 拒绝令牌。即使 `date_signed` 有值，也不能据此认定签名有效 |
| [`SignatureExpired`](src/itsdangerous/timed.py#L137) | 指定 `max_age` 后，令牌年龄超过上限或小于零 | 拒绝令牌并允许重新申请。若签发时间在未来，检查系统时钟 |

运行 `PYTHONPATH=src python3 exception_demo.py` 查看[异常处理示例](exception_demo.py)。
同样调用 `TimedSerializer.loads()`，完全没有分隔符的输入会触发 `BadSignature`，
而签名正确但缺少时间戳的普通令牌会触发 `BadTimeSignature`。只有验签和反序列化都成功，
才使用返回的数据。验签通过后若载荷解析失败，会抛出单独的 [`BadPayload`](src/itsdangerous/exc.py#L92)，
它和 `BadSignature` 都直接继承 `BadData`。

## 4. 建议用固定令牌测试 HMAC 派生的兼容性

现有 [`test_key_derivation`](tests/test_itsdangerous/test_signer.py#L67) 对四种模式都做了签名再验签的往返测试。
如果派生逻辑发生变化，签发和验签两端可能一起改变，往返测试仍能通过，但旧版令牌可能无法读取。
[`test_digests`](tests/test_itsdangerous/test_serializer.py#L186) 已检查固定的令牌值，使用的是默认派生模式。

建议给 `key_derivation="hmac"` 也加一组固定输入和预期输出。下面的预期值用 Python 标准库
`hmac.digest` 和 `base64.urlsafe_b64encode` 独立计算，密钥仅用于测试。

```python
import hashlib

from itsdangerous import Serializer

s = Serializer(
    b"dev key",
    salt=b"dev salt",
    signer_kwargs={"key_derivation": "hmac", "digest_method": hashlib.sha256},
)
expected = "[42].PTe5Q3P0S7P08spD2CugKqnEeP0uEjBN73GjQIkq_qY"
assert s.dumps([42]) == expected
assert s.loads(expected) == [42]
```
