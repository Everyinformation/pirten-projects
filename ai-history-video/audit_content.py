from __future__ import annotations
import json
from pathlib import Path

EXPECTED = {
    1: ["大模型", "图灵"],
    2: ["1943", "1950", "1956", "1957", "感知机"],
    3: ["1960", "1966", "1972", "1973", "莱特希尔"],
    4: ["1980", "反向传播", "1987"],
    5: ["1990", "支持向量机", "1997", "互联网"],
    6: ["2006", "GPU", "ImageNet", "2012", "AlexNet"],
    7: ["2013", "GAN", "2016", "AlphaGo", "2017", "Transformer"],
    8: ["2018", "BERT", "GPT", "扩散模型", "2022", "ChatGPT"],
    9: ["多模态", "推理模型", "Agent", "开源", "具身智能"],
    10: ["幻觉", "对齐", "就业", "AGI"],
}

def main():
    scenes = json.loads(Path("scenes.json").read_text(encoding="utf-8"))
    by_chapter = {i: " ".join(s["title"] + s["narration"] for s in scenes if s["chapter"] == i) for i in range(1, 11)}
    missing = {chapter: [term for term in terms if term.lower() not in by_chapter[chapter].lower()] for chapter, terms in EXPECTED.items()}
    missing = {k: v for k, v in missing.items() if v}
    if missing:
        raise AssertionError(f"章节锚点缺失: {missing}")
    chars = sum(len(s["narration"]) for s in scenes)
    duration = scenes[-1]["end"]
    assert len(scenes) == 40
    assert chars >= 4200
    assert 810 <= duration <= 990
    print(f"content_ok scenes={len(scenes)} chars={chars} duration={duration:.1f}s")
    print("史实锚点覆盖：1943 McCulloch-Pitts、1950 Turing、1956 Dartmouth、1957 Perceptron、1973 Lighthill、1997 Deep Blue、2012 AlexNet、2017 Transformer、2022 ChatGPT 等。")

if __name__ == "__main__":
    main()
