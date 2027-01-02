from __future__ import annotations
import json
import hashlib
import subprocess
import time
from pathlib import Path
from PIL import ImageDraw, Image
import visuals
import render_v2

SUPPORTED = {"keyword", "timeline", "person", "cards", "chart", "network", "compare", "table"}

def main():
    subprocess.run(["python3", "-m", "compileall", "-q", "."], check=True)
    scenes = json.loads(Path("scenes.json").read_text(encoding="utf-8"))
    assert {s["visual"] for s in scenes} <= SUPPORTED
    assert Path(visuals.FONT_REGULAR).exists() and Path(visuals.FONT_BOLD).exists()
    assert (visuals.W, visuals.H) == (1920, 1080)
    probe = Image.new("RGBA", (visuals.W, visuals.H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(probe)
    max_title = 0
    for scene in scenes:
        box = draw.textbbox((0, 0), scene["title"], font=visuals.font(58, True), stroke_width=2)
        width = box[2] - box[0]
        max_title = max(max_title, width)
        assert visuals.SAFE[0] + width < visuals.SAFE[2], (scene["id"], width)
    start = time.perf_counter()
    scene = scenes[0]
    for i in range(6):
        base = visuals.background(42, scene["chapter"], i / 6)
        visuals.draw_scene(base, scene, i / 6)
    elapsed = time.perf_counter() - start
    assert visuals.static_background.cache_info().currsize >= 1
    assert elapsed < 8.0, elapsed
    subprocess.run(["bash", "-n", "encode_4k60.sh"], check=True)
    # 确定性：相同种子、场景和进度必须得到相同像素。
    a = visuals.draw_scene(visuals.ken_burns(visuals.background(42, scene["chapter"], .5), .5), scene, .5).convert("RGB").tobytes()
    b = visuals.draw_scene(visuals.ken_burns(visuals.background(42, scene["chapter"], .5), .5), scene, .5).convert("RGB").tobytes()
    assert hashlib.sha256(a).digest() == hashlib.sha256(b).digest()
    # 断点续渲：完整片段通过时长校验，损坏或空文件必须被拒绝。
    segment = Path("segments_v2/s01.mp4")
    if segment.exists():
        assert render_v2.is_valid_segment(segment, render_v2.expected_frames(scenes[0]))
    invalid = Path("/tmp/ai_history_invalid_segment.mp4")
    invalid.write_bytes(b"broken")
    assert not render_v2.is_valid_segment(invalid, 30)
    invalid.unlink(missing_ok=True)
    render_fps = 6 / max(elapsed, 1e-6)
    expected_hours = 915 * 30 / render_fps / 3600
    print(f"code_ok master={visuals.W}x{visuals.H}@30 visuals={len({s['visual'] for s in scenes})} max_title_px={max_title} 6frames={elapsed:.2f}s render_fps={render_fps:.2f} estimated_full_hours={expected_hours:.2f} deterministic=ok checkpoint=ok")

if __name__ == "__main__":
    main()
