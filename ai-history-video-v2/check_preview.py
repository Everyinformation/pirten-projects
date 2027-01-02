from __future__ import annotations
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image

OUT = Path("preview_frames")
OUT.mkdir(exist_ok=True)
subprocess.run([
    "/usr/bin/ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", "preview.mp4",
    "-vf", "select='eq(n,0)+eq(n,60)+eq(n,180)+eq(n,300)'", "-fps_mode", "vfr", str(OUT / "%02d.png")
], check=True)
files = sorted(OUT.glob("*.png"))
assert len(files) == 4, files
for path in files:
    im = Image.open(path).convert("RGB")
    arr = np.asarray(im)
    assert im.size == (1280, 720)
    mean = float(arr.mean())
    dark = float((arr.mean(axis=2) < 3).mean())
    variance = float(arr.mean(axis=2).std())
    assert mean > 8 and variance > 3 and dark < 0.97, (path, mean, variance, dark)
    print(path.name, f"mean={mean:.2f}", f"std={variance:.2f}", f"dark={dark:.3f}")
print("preview_frames_ok", len(files))
