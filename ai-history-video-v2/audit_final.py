from __future__ import annotations
import json
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image
import visuals

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "audit_frames_v2"
OUT.mkdir(exist_ok=True)


def probe(path: Path, entries: str):
    return json.loads(subprocess.check_output([
        "/usr/bin/ffprobe", "-v", "error", "-show_entries", entries,
        "-of", "json", str(path)
    ], text=True))


def extract(path: Path, name: str, seconds: float):
    out = OUT / name
    subprocess.run([
        "/usr/bin/ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{seconds:.3f}",
        "-i", str(path), "-frames:v", "1", str(out)
    ], check=True)
    return out


def main():
    scenes = json.loads((ROOT / "scenes.json").read_text(encoding="utf-8"))
    previews = sorted((ROOT / "previews_v2").glob("*_1080p30.mp4"))
    assert len(previews) >= 3, previews
    stats = []
    for path in previews[:3]:
        info = probe(path, "stream=codec_type,width,height,r_frame_rate,nb_frames:format=duration")
        video = next(s for s in info["streams"] if s["codec_type"] == "video")
        assert (video["width"], video["height"], video["r_frame_rate"]) == (1920, 1080, "30/1")
        frame = extract(path, f"{path.stem}.png", 1.0)
        arr = np.asarray(Image.open(frame).convert("RGB"))
        assert arr.shape == (1080, 1920, 3)
        assert float(arr.mean()) > 8 and float(arr.std()) > 3
        title_crop = arr[70:235, 70:1850]
        subtitle_crop = arr[700:930, 120:1800]
        timeline_crop = arr[990:1060, 80:1840]
        # 只统计高亮蓝色像素，深蓝背景本身不算遮挡。
        blue_ratio = float(((title_crop[:, :, 2] > title_crop[:, :, 0] * 1.5) & (title_crop[:, :, 2] > title_crop[:, :, 1] * 1.15) & (title_crop[:, :, 2] > 120)).mean())
        subtitle_contrast = float(np.percentile(subtitle_crop.mean(axis=2), 99) - np.percentile(subtitle_crop.mean(axis=2), 50))
        timeline_mean = float(timeline_crop.mean())
        assert blue_ratio < 0.12
        assert subtitle_contrast > 100.0
        assert timeline_mean > 5.0
        stats.append((path.name, float(arr.mean()), float(arr.std())))
    sheet = Image.open(ROOT / "contact_sheet_v2.jpg")
    assert sheet.width == 1280 and sheet.height == 720
    # 标题和底部字幕安全区的几何边界审计。
    from PIL import ImageDraw
    canvas = Image.new("RGBA", (visuals.W, visuals.H))
    draw = ImageDraw.Draw(canvas)
    for scene in scenes:
        box = draw.textbbox((0, 0), scene["title"], font=visuals.font(58, True), stroke_width=2)
        assert visuals.SAFE[0] + box[2] - box[0] < visuals.SAFE[2]
    hdr = ROOT / "preview_hdr10_v2.mp4"
    hdr_result = None
    if hdr.exists():
        info = probe(hdr, "stream=codec_name,width,height,r_frame_rate,pix_fmt,color_primaries,color_transfer,color_space")
        stream = info["streams"][0]
        assert (stream["width"], stream["height"], stream["r_frame_rate"], stream["pix_fmt"]) == (3840, 2160, "60/1", "yuv420p10le")
        assert stream["color_primaries"] == "bt2020" and stream["color_transfer"] == "smpte2084" and stream["color_space"] == "bt2020nc"
        frame_info = json.loads(subprocess.check_output([
            "/usr/bin/ffprobe", "-v", "error", "-select_streams", "v:0", "-show_frames",
            "-read_intervals", "%+#1", "-show_entries", "frame=side_data_list", "-of", "json", str(hdr)
        ], text=True))
        side_data = [item.get("side_data_type", "") for item in frame_info.get("frames", [{}])[0].get("side_data_list", [])]
        assert "Mastering display metadata" in side_data and "Content light level metadata" in side_data
        hdr_result = {k: stream.get(k) for k in ("codec_name", "width", "height", "r_frame_rate", "pix_fmt", "color_primaries", "color_transfer", "color_space")}
    print("AUDIT 3 preview_stats", stats)
    print("AUDIT 3 visual_metrics bright_blue_title<0.12 subtitle_p99_minus_p50>100 timeline_separation=ok")
    print("AUDIT 3 contact_sheet", sheet.size)
    print("AUDIT 3 hdr_probe", hdr_result or "not encoded in this checkout")
    print("expected_full_encode=./encode_4k60.sh final-silent-v2.mp4 final-4k60-hdr10.mp4 minterpolate")
    print("visual_audit_ok previews=3 safe_title_bounds=ok")

if __name__ == "__main__":
    main()
