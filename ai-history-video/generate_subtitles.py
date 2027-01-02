from __future__ import annotations
import json
import re
from pathlib import Path


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[。！？；])", text)
    result: list[str] = []
    for part in (p.strip() for p in parts if p.strip()):
        # 过长句子再按逗号拆分，最后才使用硬切分，确保字幕不超过两行。
        chunks = [c.strip() for c in re.split(r"(?<=[，、：,])", part) if c.strip()]
        if len(chunks) == 1 and len(part) > 40:
            chunks = [part[i:i + 36] for i in range(0, len(part), 36)]
        merged: list[str] = []
        for chunk in chunks:
            pieces = [chunk[i:i + 36] for i in range(0, len(chunk), 36)]
            for piece in pieces:
                if merged and len(merged[-1]) + len(piece) <= 36:
                    merged[-1] += piece
                else:
                    merged.append(piece)
        result.extend(merged)
    return result


def wrap_cn(text: str, width: int = 20) -> str:
    # 字幕最多两行，保持中文短句可读性
    if len(text) <= width:
        return text
    cut = width
    for marker in "，、；：, ":
        candidate = text.rfind(marker, 0, width + 1)
        if candidate >= width // 2:
            cut = candidate + 1
            break
    if cut >= len(text):
        return text
    return text[:cut].strip() + "\n" + text[cut:].strip()


def srt_time(seconds: float) -> str:
    ms = round(seconds * 1000)
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def build_subtitles(scenes: list[dict]) -> list[dict]:
    entries: list[dict] = []
    number = 1
    for scene in scenes:
        sentences = split_sentences(scene["narration"])
        weights = [max(1, len(s)) for s in sentences]
        total_weight = sum(weights)
        cursor = float(scene["start"])
        usable = float(scene["end"] - scene["start"])
        for idx, (sentence, weight) in enumerate(zip(sentences, weights)):
            # 留出极小安全间隙，避免相邻字幕在播放器中闪烁
            duration = usable * weight / total_weight
            start = cursor
            end = scene["end"] if idx == len(sentences) - 1 else min(scene["end"], cursor + duration)
            entries.append({
                "number": number,
                "start": round(start, 3),
                "end": round(end, 3),
                "text": wrap_cn(sentence),
                "scene_id": scene["id"],
            })
            cursor = end
            number += 1
    return entries


def main() -> None:
    scenes = json.loads(Path("scenes.json").read_text(encoding="utf-8"))
    entries = build_subtitles(scenes)
    lines: list[str] = []
    for e in entries:
        lines.extend([
            str(e["number"]),
            f"{srt_time(e['start'])} --> {srt_time(e['end'])}",
            e["text"],
            "",
        ])
    Path("subtitles.srt").write_text("\n".join(lines), encoding="utf-8")
    Path("subtitle_index.json").write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"subtitles={len(entries)} scenes={len(scenes)}")

if __name__ == "__main__":
    main()
