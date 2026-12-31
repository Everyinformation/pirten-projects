"""对比 Flask JSON 的 Unicode 转义与直接输出，验证文本往返不变。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from flask import Flask, jsonify, request


def create_app(*, ensure_ascii: bool):
    app = Flask(__name__)
    app.json.ensure_ascii = ensure_ascii

    @app.post("/echo")
    def echo():
        text = request.get_json()["text"]
        return jsonify(text=text)

    return app


if __name__ == "__main__":
    # 末尾的 é 由字母 e 和组合重音符 U+0301 两个码点组成。
    text = "中文 🍵 Cafe\u0301"
    payload = {"text": text}

    for ensure_ascii in (True, False):
        client = create_app(ensure_ascii=ensure_ascii).test_client()
        response = client.post("/echo", json=payload)
        assert response.status_code == 200
        assert response.is_json
        assert response.get_json() == payload

        body = response.get_data(as_text=True).strip()
        if ensure_ascii:
            assert body.isascii() and r"\u4e2d" in body
        else:
            assert text.encode("utf-8") in response.data
        print(f"ensure_ascii={ensure_ascii}  {body}")

    print("原文码点数", len(text))
    print("原文 UTF-8 字节数", len(text.encode("utf-8")))
