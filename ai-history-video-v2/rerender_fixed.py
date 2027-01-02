from __future__ import annotations
from pathlib import Path
from render import render_scene, concat_segments, load_data

ROOT = Path(__file__).resolve().parent
SEGMENTS = ROOT / "rendered_segments_fixed"

def main():
    scenes, subtitles = load_data()
    SEGMENTS.mkdir(exist_ok=True)
    paths = []
    total_frames = 0
    for scene in scenes:
        path = SEGMENTS / f"{scene['id']}.mp4"
        path.unlink(missing_ok=True)
        print(f"render {scene['id']} {scene['start']:.1f}-{scene['end']:.1f}", flush=True)
        frames = render_scene(scene, subtitles, path, seed=42)
        total_frames += frames
        paths.append(path)
        print(f"done {scene['id']} frames={frames} total={total_frames}", flush=True)
    concat_segments(paths, ROOT / "final-silent.mp4")
    print(f"wrote final-silent.mp4 segments={len(paths)} frames={total_frames}", flush=True)

if __name__ == "__main__":
    main()
