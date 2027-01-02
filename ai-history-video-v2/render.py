from __future__ import annotations
import argparse
import json
import math
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

from visuals import W, H, background, draw_scene, draw_subtitle

FPS = 12
ROOT = Path(__file__).resolve().parent


def load_data():
    scenes = json.loads((ROOT / "scenes.json").read_text(encoding="utf-8"))
    subtitles = json.loads((ROOT / "subtitle_index.json").read_text(encoding="utf-8"))
    return scenes, subtitles


def subtitle_for(t: float, subtitles: list[dict], pointer: int) -> tuple[str, int]:
    while pointer + 1 < len(subtitles) and t >= subtitles[pointer]["end"] - 1e-6:
        pointer += 1
    if subtitles and subtitles[pointer]["start"] - 1e-6 <= t < subtitles[pointer]["end"] + 1e-6:
        return subtitles[pointer]["text"], pointer
    return "", pointer


def render_scene(scene: dict, subtitles: list[dict], output: Path, max_seconds: float | None = None, seed: int = 42) -> int:
    scene_start = float(scene["start"])
    duration = float(scene["end"] - scene["start"])
    if max_seconds is not None:
        duration = min(duration, max(0.0, max_seconds - scene_start))
    frame_count = int(round(duration * FPS))
    if frame_count <= 0:
        return 0
    output.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "/usr/bin/ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-an", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "22", "-pix_fmt", "yuv420p",
        str(output),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    pointer = 0
    try:
        for frame in range(frame_count):
            local = frame / FPS
            absolute = scene_start + local
            progress = local / max(duration, 1e-6)
            base = background(seed + int(scene["id"][1:]), int(scene["chapter"]), progress)
            image = draw_scene(base, scene, progress)
            caption, pointer = subtitle_for(absolute, subtitles, pointer)
            image = draw_subtitle(image, caption)
            proc.stdin.write(image.convert("RGB").tobytes())
    finally:
        if proc.stdin:
            proc.stdin.close()
    code = proc.wait()
    if code != 0:
        raise RuntimeError(f"ffmpeg scene failed code={code} scene={scene['id']}")
    return frame_count


def concat_segments(segments: list[Path], output: Path) -> None:
    listing = output.with_suffix(".concat.txt")
    listing.write_text("\n".join(f"file '{p.as_posix()}'" for p in segments) + "\n", encoding="utf-8")
    cmd = [
        "/usr/bin/ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "concat", "-safe", "0", "-i", str(listing),
        "-an", "-c", "copy", str(output),
    ]
    subprocess.run(cmd, check=True)
    listing.unlink(missing_ok=True)


def render(seconds: float, output: Path, full: bool) -> None:
    scenes, subtitles = load_data()
    if full:
        seconds = float(scenes[-1]["end"])
    with tempfile.TemporaryDirectory(prefix="ai_history_segments_", dir=ROOT) as tmp:
        tmpdir = Path(tmp)
        segments: list[Path] = []
        frames = 0
        for scene in scenes:
            if scene["start"] >= seconds - 1e-9:
                break
            seg = tmpdir / f"{scene['id']}.mp4"
            frames += render_scene(scene, subtitles, seg, max_seconds=seconds)
            segments.append(seg)
            print(f"rendered {scene['id']} frames={frames}")
        concat_segments(segments, output)
    print(f"wrote {output} frames={frames} nominal_duration={frames/FPS:.3f}s")


def main() -> None:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preview", type=float, help="渲染前 N 秒")
    mode.add_argument("--full", action="store_true", help="渲染全片")
    parser.add_argument("--output", default=None)
    args = parser.parse_args()
    if args.preview is not None:
        output = Path(args.output or "preview.mp4")
        render(args.preview, output, full=False)
    else:
        output = Path(args.output or "final-silent.mp4")
        render(0, output, full=True)

if __name__ == "__main__":
    main()
