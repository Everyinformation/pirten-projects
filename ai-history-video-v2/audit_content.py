from __future__ import annotations
import json
from pathlib import Path

EXPECTED = {
    1: ["大模型", "图灵"], 2: ["1943", "1950", "1956", "1957", "感知机"],
    3: ["1960", "1966", "1972", "1973", "莱特希尔"], 4: ["1980", "反向传播", "1987"],
    5: ["1990", "支持向量机", "1997", "互联网"], 6: ["2006", "GPU", "ImageNet", "2012", "AlexNet"],
    7: ["2013", "GAN", "2016", "AlphaGo", "2017", "Transformer"], 8: ["2018", "BERT", "GPT", "扩散模型", "2022", "ChatGPT"],
    9: ["多模态", "推理模型", "Agent", "开源", "具身智能"], 10: ["幻觉", "对齐", "就业", "AGI"],
}

def main():
    scenes = json.loads(Path("scenes.json").read_text(encoding="utf-8"))
    by_chapter = {i: " ".join(s["title"] + s["narration"] for s in scenes if s["chapter"] == i) for i in range(1, 11)}
    missing = {chapter: [term for term in terms if term.lower() not in by_chapter[chapter].lower()] for chapter, terms in EXPECTED.items()}
    missing = {k: v for k, v in missing.items() if v}
    if missing:
        raise AssertionError(f"章节锚点缺失: {missing}")
    covered = sum(bool(s.get("citations")) for s in scenes) / len(scenes)
    assert covered >= 0.90, covered
    allowed = {"paper_card", "chart", "diagram", "timeline", "nameplate"}
    assert {s["evidence"] for s in scenes} <= allowed
    for scene in scenes:
        for citation in scene["citations"]:
            assert {"author", "year", "venue", "title"} <= set(citation)
        if scene.get("chart"):
            assert scene["chart"].get("source")
            assert all(isinstance(row["value"], (int, float)) for row in scene["chart"]["data"])
    chars = sum(len(s["narration"]) for s in scenes)
    duration = scenes[-1]["end"]
    assert len(scenes) == 40 and chars >= 4200 and duration == 915.0
    print(f"content_ok scenes={len(scenes)} chars={chars} duration={duration:.1f}s citation_coverage={covered:.1%} charts={sum('chart' in s for s in scenes)}")

if __name__ == "__main__":
    main()
