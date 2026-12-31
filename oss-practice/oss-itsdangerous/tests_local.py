"""在仓库根目录运行 python3 tests_local.py -v。"""

import hashlib
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

# 直接测试当前工作区的源码，无需安装包。
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from itsdangerous import BadSignature
from itsdangerous import BadTimeSignature
from itsdangerous import RotatingSerializer
from itsdangerous import Serializer
from itsdangerous import SignatureExpired
from itsdangerous import TimedSerializer
from itsdangerous import TimestampSigner
from itsdangerous import URLSafeSerializer
from itsdangerous import URLSafeTimedSerializer


class TestSerializerBoundaries(unittest.TestCase):
    def test_empty_secret_key(self):
        # 记录当前版本接受空密钥的行为。实际应用应使用随机密钥。
        data = {"user_id": 42}
        for key in ("", b""):
            with self.subTest(key=key):
                serializer = Serializer(key)
                token = serializer.dumps(data)
                self.assertEqual(serializer.loads(token), data)
                with self.assertRaises(BadSignature):
                    Serializer("different-key").loads(token)

    def test_large_payload(self):
        # 1 MiB 文本，分别覆盖直接签名和 URL 安全序列化的压缩路径。
        data = "0123456789abcdef" * 65_536
        for cls in (Serializer, URLSafeSerializer):
            with self.subTest(serializer=cls.__name__):
                serializer = cls("test-key")
                token = serializer.dumps(data)
                self.assertEqual(serializer.loads(token), data)

    def test_expiration_boundary(self):
        serializer = URLSafeTimedSerializer("test-key")
        data = {"user_id": 42}
        issued_at = 1_700_000_000
        with patch.object(TimestampSigner, "get_timestamp") as now:
            now.return_value = issued_at
            token = serializer.dumps(data)
            for max_age in (0, 10):
                with self.subTest(max_age=max_age):
                    now.return_value = issued_at + max_age
                    self.assertEqual(serializer.loads(token, max_age=max_age), data)

                    now.return_value += 1
                    with self.assertRaises(SignatureExpired):
                        serializer.loads(token, max_age=max_age)


class TestSerializerCompatibility(unittest.TestCase):
    def test_hmac_sha256_known_token(self):
        # NOTES.md 中用标准库独立计算的固定令牌，检查跨版本兼容性。
        serializer = Serializer(
            b"dev key",
            salt=b"dev salt",
            signer_kwargs={"key_derivation": "hmac", "digest_method": hashlib.sha256},
        )
        expected = "[42].PTe5Q3P0S7P08spD2CugKqnEeP0uEjBN73GjQIkq_qY"
        self.assertEqual(serializer.dumps([42]), expected)
        self.assertEqual(serializer.loads(expected), [42])

    def test_compressed_unicode_with_custom_separator(self):
        serializer = URLSafeTimedSerializer("test-key", signer_kwargs={"sep": "~"})
        data = {"消息": "你好，世界！🌍" * 100}
        token = serializer.dumps(data)
        self.assertTrue(token.startswith("."))  # 压缩标记与分隔符相互独立
        self.assertEqual(token.count("~"), 2)
        self.assertEqual(serializer.loads(token.encode("ascii")), data)

    def test_wrong_salt_skips_deserialization(self):
        serializer = Serializer("test-key", salt="email-confirm")
        token = serializer.dumps({"user_id": 42})
        with patch.object(serializer, "load_payload") as load_payload:
            with self.assertRaises(BadSignature):
                serializer.loads(token, salt="password-reset")
            load_payload.assert_not_called()
        self.assertEqual(serializer.loads(token), {"user_id": 42})

    def test_invalid_signature_takes_priority_over_expiration(self):
        serializer = TimedSerializer("test-key")
        with patch.object(TimestampSigner, "get_timestamp", return_value=100) as now:
            token = serializer.dumps(42)
            changed = token.replace("42", "99", 1)
            now.return_value = 111
            with self.assertRaises(SignatureExpired):
                serializer.loads(token, max_age=10)
            with self.assertRaises(BadTimeSignature) as error:
                serializer.loads(changed, max_age=10)
            # SignatureExpired 也继承 BadTimeSignature，需要区分两者。
            self.assertNotIsInstance(error.exception, SignatureExpired)

    def test_retired_key_is_unavailable_to_fallback_signers(self):
        legacy = {"digest_method": hashlib.sha256}
        old_token = Serializer("old", signer_kwargs=legacy).dumps(42)
        rotating = RotatingSerializer(
            ["old", "new"],
            signer_kwargs={"digest_method": hashlib.sha512},
            fallback_signers=[legacy],
        )
        new_token = rotating.dumps(42)
        self.assertEqual(rotating.loads(old_token), 42)
        rotating.retire_oldest()
        with self.assertRaises(BadSignature):
            rotating.loads(old_token)
        self.assertEqual(rotating.loads(new_token), 42)


if __name__ == "__main__":
    unittest.main()
