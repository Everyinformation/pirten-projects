from __future__ import annotations
import json
import subprocess
from pathlib import Path
from render import render_scene, concat_segments, load_data

ROOT = Path(__file__).resolve().parent
SEGMENTS = ROOT / "ai_history_segments_6l23n4ac"
FPS = 12

def valid_segment(path: Path, expected: float) -> bool:
    try:
        value = subprocess.check_output([
            "/usr/bin/ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=nw=1:nk=1", str(path)
        ], text=True, stderr=subprocess.DEVNULL).strip()
        return abs(float(value) - expected) < 0.08
    except Exception:
        return False

def main():
    scenes, subtitles = load_data()
    SEGMENTS.mkdir(exist_ok=True)
    segments = []
    frames = 0
    for scene in scenes:
        expected = float(scene["end"] - scene["start"])
        path = SEGMENTS / f"{scene['id']}.mp4"
        if valid_segment(path, expected):
            print(f"reuse {scene['id']} {expected:.1f}s", flush=True)
        else:
            path.unlink(missing_ok=True)
            print(f"render {scene['id']} {expected:.1f}s", flush=True)
            count = render_scene(scene, subtitles, path, seed=42)
            frames += count
            print(f"done {scene['id']} frames={count}", flush=True)
        segments.append(path)
    concat_segments(segments, ROOT / "final-silent.mp4")
    print(f"final-silent.mp4 segments={len(segments)} newly_rendered_frames={frames}", flush=True)

if __name__ == "__main__":
    main()
