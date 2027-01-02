from __future__ import annotations
import argparse
import bisect
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image

from visuals import W, H, background, draw_scene, draw_subtitle, ken_burns, static_background

FPS = 30
ROOT = Path(__file__).resolve().parent
SEGMENT_DIR = ROOT / "segments_v2"


def load_data():
    scenes = json.loads((ROOT / "scenes.json").read_text(encoding="utf-8"))
    subtitles = json.loads((ROOT / "subtitle_index.json").read_text(encoding="utf-8"))
    return scenes, subtitles


def subtitle_for(t: float, subtitles: list[dict]) -> str:
    if not subtitles:
        return ""
    starts = [float(x["start"]) for x in subtitles]
    i = bisect.bisect_right(starts, t) - 1
    if i >= 0 and float(subtitles[i]["start"]) - 1e-6 <= t < float(subtitles[i]["end"]) + 1e-6:
        return str(subtitles[i]["text"])
    return ""


def expected_frames(scene: dict, end: float | None = None) -> int:
    stop = float(scene["end"]) if end is None else min(float(scene["end"]), float(end))
    return max(0, int(round((stop - float(scene["start"])) * FPS)))


def ffprobe_duration(path: Path) -> float | None:
    if not path.exists() or path.stat().st_size < 20_000:
        return None
    try:
        out = subprocess.check_output([
            "/usr/bin/ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path)
        ], text=True, stderr=subprocess.DEVNULL).strip()
        return float(out)
    except (ValueError, subprocess.CalledProcessError):
        return None


def is_valid_segment(path: Path, frames: int) -> bool:
    duration = ffprobe_duration(path)
    return duration is not None and abs(duration - frames / FPS) <= 0.08


def render_scene(scene: dict, subtitles: list[dict], output: Path, max_seconds: float | None = None,
                 seed: int = 42, force: bool = False) -> tuple[int, float]:
    scene_start = float(scene["start"])
    stop = float(scene["end"]) if max_seconds is None else min(float(scene["end"]), float(max_seconds))
    frames = expected_frames(scene, stop)
    if frames <= 0:
        return 0, 0.0
    if not force and is_valid_segment(output, frames):
        return frames, 0.0
    output.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "/usr/bin/ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-an", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(output),
    ]
    started = time.perf_counter()
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    cached_camera_layer = None
    try:
        for frame in range(frames):
            local = frame / FPS
            absolute = scene_start + local
            progress = local / max((stop - scene_start), 1e-6)
            # Ken Burns 静态层每两帧更新一次，输出仍为 30fps，避免重复缩放占满 CPU。
            if frame % 2 == 0 or cached_camera_layer is None:
                base = background(seed + int(scene["id"][1:]), int(scene["chapter"]), progress)
                cached_camera_layer = ken_burns(base, progress)
            base = cached_camera_layer
            image = draw_scene(base, scene, progress)
            image = draw_subtitle(image, subtitle_for(absolute, subtitles))
            try:
                proc.stdin.write(image.convert("RGB").tobytes())
            except BrokenPipeError as exc:
                raise RuntimeError(f"ffmpeg stdin closed for {scene['id']}") from exc
    finally:
        if proc.stdin:
            proc.stdin.close()
    code = proc.wait()
    elapsed = time.perf_counter() - started
    if code != 0:
        raise RuntimeError(f"ffmpeg scene failed code={code} scene={scene['id']}")
    return frames, elapsed


def concat_segments(segments: list[Path], output: Path) -> None:
    if not segments:
        raise ValueError("no segments to concatenate")
    listing = output.with_suffix(".concat.txt")
    listing.write_text("\n".join(f"file '{p.as_posix()}'" for p in segments) + "\n", encoding="utf-8")
    cmd = [
        "/usr/bin/ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "concat", "-safe", "0", "-i", str(listing), "-an", "-c", "copy", str(output),
    ]
    subprocess.run(cmd, check=True)
    listing.unlink(missing_ok=True)


def render_preview_scenes(scene_ids: list[str], output_dir: Path, seconds: float | None = None) -> list[Path]:
    scenes, subtitles = load_data()
    by_id = {s["id"]: s for s in scenes}
    output_dir.mkdir(parents=True, exist_ok=True)
    result = []
    for sid in scene_ids:
        if sid not in by_id:
            raise ValueError(f"unknown scene id {sid}")
        scene = by_id[sid]
        out = output_dir / f"{sid}_1080p30.mp4"
        stop = float(scene["start"]) + min(float(scene["duration"]), seconds or 6.0)
        frames, elapsed = render_scene(scene, subtitles, out, max_seconds=stop, force=True)
        print(f"preview {sid}: frames={frames} elapsed={elapsed:.2f}s realtime={frames/FPS/max(elapsed,1e-6):.2f}x -> {out}")
        result.append(out)
    return result


def write_contact_sheet(paths: list[Path], output: Path) -> None:
    thumbs = []
    for path in paths:
        thumb_path = output.with_name(output.stem + f"_{path.stem}.jpg")
        subprocess.run([
            "/usr/bin/ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", "1", "-i", str(path),
            "-frames:v", "1", "-vf", "scale=640:-1", str(thumb_path)
        ], check=True)
        thumbs.append(Image.open(thumb_path).convert("RGB"))
    if not thumbs:
        return
    cell_w, cell_h = 640, 360
    sheet = Image.new("RGB", (cell_w * 2, cell_h * math.ceil(len(thumbs)/2)), (10, 15, 25))
    for i, im in enumerate(thumbs):
        sheet.paste(im.resize((cell_w, cell_h)), ((i % 2) * cell_w, (i // 2) * cell_h))
    sheet.save(output, quality=92)
    for p in output.parent.glob(output.stem + "_*.jpg"):
        p.unlink(missing_ok=True)


def render(seconds: float, output: Path, full: bool, resume: bool = True) -> None:
    scenes, subtitles = load_data()
    if full:
        seconds = float(scenes[-1]["end"])
    SEGMENT_DIR.mkdir(exist_ok=True)
    segments: list[Path] = []
    frames = 0
    total_started = time.perf_counter()
    for scene in scenes:
        if float(scene["start"]) >= seconds - 1e-9:
            break
        stop = min(float(scene["end"]), seconds)
        seg = SEGMENT_DIR / f"{scene['id']}.mp4"
        expected = expected_frames(scene, stop)
        count, elapsed = render_scene(scene, subtitles, seg, max_seconds=seconds, force=not resume)
        frames += count
        segments.append(seg)
        status = "reused" if elapsed == 0 else f"rendered {elapsed:.2f}s"
        print(f"{scene['id']} frames={count} total={frames} {status}")
    concat_segments(segments, output)
    elapsed = time.perf_counter() - total_started
    print(f"wrote {output} frames={frames} nominal_duration={frames/FPS:.3f}s elapsed={elapsed:.2f}s realtime={frames/FPS/max(elapsed,1e-6):.2f}x")


def main() -> None:
    parser = argparse.ArgumentParser(description="AI history v2 1920x1080@30 renderer")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preview", type=float, help="render first N seconds")
    mode.add_argument("--preview-scenes", help="comma-separated scene ids, 6 seconds each")
    mode.add_argument("--full", action="store_true", help="render all 915 seconds")
    mode.add_argument("--benchmark", action="store_true", help="render 1 second and report fps")
    parser.add_argument("--output", default=None)
    parser.add_argument("--no-resume", action="store_true")
    args = parser.parse_args()
    if args.benchmark:
        scenes, subtitles = load_data()
        count, elapsed = render_scene(scenes[0], subtitles, ROOT / "benchmark_v2.mp4", max_seconds=1.0, force=True)
        print(json.dumps({"frames": count, "elapsed_seconds": round(elapsed, 3), "render_fps": round(count/max(elapsed,1e-6), 2), "master": f"{W}x{H}@{FPS}"}))
    elif args.preview_scenes:
        paths = render_preview_scenes([x.strip() for x in args.preview_scenes.split(",") if x.strip()], ROOT / "previews_v2")
        sheet = ROOT / "contact_sheet_v2.jpg"
        write_contact_sheet(paths, sheet)
        print(f"wrote {sheet}")
    elif args.preview is not None:
        render(args.preview, Path(args.output or "preview_v2.mp4"), full=False, resume=not args.no_resume)
    else:
        render(0, Path(args.output or "final-silent-v2.mp4"), full=True, resume=not args.no_resume)


if __name__ == "__main__":
    main()
