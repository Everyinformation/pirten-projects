from __future__ import annotations
import json
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image

OUT = Path("audit_frames")
OUT.mkdir(exist_ok=True)

def extract(name: str, seconds: float):
    path = OUT / name
    subprocess.run([
        "/usr/bin/ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-ss", f"{seconds:.3f}", "-i", "final.mp4", "-frames:v", "1", str(path)
    ], check=True)
    return path

def main():
    info = json.loads(subprocess.check_output([
        "/usr/bin/ffprobe", "-v", "error", "-show_entries",
        "format=duration:stream=codec_type,width,height,r_frame_rate,nb_frames",
        "-of", "json", "final.mp4"], text=True))
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    audio = next(s for s in info["streams"] if s["codec_type"] == "audio")
    duration = float(info["format"]["duration"])
    assert abs(duration - 915.0) < 0.1
    assert (video["width"], video["height"], video["r_frame_rate"], video["nb_frames"]) == (1280, 720, "12/1", "10980")
    assert audio["codec_type"] == "audio"
    scenes = json.loads(Path("scenes.json").read_text(encoding="utf-8"))
    subtitles = json.loads(Path("subtitle_index.json").read_text(encoding="utf-8"))
    points = [0.5, scenes[19]["start"] + 0.5, scenes[-1]["start"] + 0.5]
    for i, point in enumerate(points):
        path = extract(f"frame_{i}.png", point)
        arr = np.asarray(Image.open(path).convert("RGB"))
        assert arr.shape == (720, 1280, 3)
        assert float(arr.mean()) > 8
        assert float(arr.std()) > 3
        print(path.name, f"mean={arr.mean():.2f}", f"std={arr.std():.2f}")
    # 抽查首、中、尾字幕时间点，确认字幕底部区域有明显绘制内容。
    for i, entry in enumerate((subtitles[0], subtitles[len(subtitles)//2], subtitles[-1])):
        point = min(duration - 0.2, entry["start"] + 0.4)
        path = extract(f"subtitle_{i}.png", point)
        arr = np.asarray(Image.open(path).convert("RGB"))
        crop = arr[570:690, 100:1180]
        assert float(crop.std()) > 4
        print(f"subtitle_spot_{i}=ok t={point:.3f} text={entry['text'].replace(chr(10), ' / ')[:28]}")
    print(f"final_ok duration={duration:.3f}s resolution=1280x720 fps=12 frames=10980 subtitles={len(subtitles)}")

if __name__ == "__main__":
    main()
