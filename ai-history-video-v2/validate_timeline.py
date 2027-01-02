from __future__ import annotations
import json
import re
from pathlib import Path

TIME_RE = re.compile(r"^(\d{2}):(\d{2}):(\d{2}),(\d{3})$")

def parse_time(value: str) -> float:
    m = TIME_RE.match(value.strip())
    if not m:
        raise ValueError(f"invalid timestamp: {value}")
    h, minute, sec, ms = map(int, m.groups())
    return h * 3600 + minute * 60 + sec + ms / 1000

def load_srt(path: str = "subtitles.srt") -> list[dict]:
    raw = Path(path).read_text(encoding="utf-8").strip()
    blocks = [b for b in raw.split("\n\n") if b.strip()]
    entries = []
    for block in blocks:
        lines = block.splitlines()
        if len(lines) < 3:
            raise AssertionError(f"字幕块行数不足: {block}")
        start, end = [parse_time(x) for x in lines[1].split(" --> ")]
        entries.append({"number": int(lines[0]), "start": start, "end": end, "text": "\n".join(lines[2:])})
    return entries

def main() -> None:
    scenes = json.loads(Path("scenes.json").read_text(encoding="utf-8"))
    subs = load_srt()
    assert len(scenes) == 40
    assert scenes[0]["start"] == 0
    for prev, curr in zip(scenes, scenes[1:]):
        assert abs(prev["end"] - curr["start"]) < 1e-6, (prev["id"], curr["id"])
    assert abs(subs[0]["start"] - scenes[0]["start"]) <= 0.001
    assert abs(subs[-1]["end"] - scenes[-1]["end"]) <= 0.001
    for entry in subs:
        assert entry["start"] < entry["end"], entry
        assert len(entry["text"].replace("\n", "")) <= 45, entry
    # 每个场景至少对应一条字幕，且字幕不越界
    for scene in scenes:
        inside = [s for s in subs if s["start"] >= scene["start"] - 0.001 and s["end"] <= scene["end"] + 0.001]
        assert inside, scene["id"]
    print(f"timeline_ok scenes={len(scenes)} subtitles={len(subs)} duration={scenes[-1]['end']:.3f}s")

if __name__ == "__main__":
    main()
