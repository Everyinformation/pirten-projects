from __future__ import annotations
import json
import subprocess
import time
from pathlib import Path
from PIL import ImageDraw, Image
import visuals

SUPPORTED = {"keyword", "timeline", "person", "cards", "chart", "network", "compare", "table"}

def main():
    subprocess.run(["python3", "-m", "compileall", "-q", "."], check=True)
    scenes = json.loads(Path("scenes.json").read_text(encoding="utf-8"))
    assert {s["visual"] for s in scenes} <= SUPPORTED
    assert Path(visuals.FONT_REGULAR).exists() and Path(visuals.FONT_BOLD).exists()
    # 几何安全区审计，长标题与字幕均应留在画布内。
    probe = Image.new("RGBA", (visuals.W, visuals.H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(probe)
    max_title = 0
    for scene in scenes:
        box = draw.textbbox((0, 0), scene["title"], font=visuals.font(42, True), stroke_width=1)
        width = box[2] - box[0]
        max_title = max(max_title, width)
        assert visuals.SAFE[0] + width < visuals.SAFE[2], (scene["id"], width)
    for line in Path("subtitles.srt").read_text(encoding="utf-8").splitlines():
        if line and not line.isdigit() and "-->" not in line:
            assert len(line) <= 40, repr(line)
    # 性能冒烟：背景缓存应存在，单帧生成耗时保持在可接受范围。
    scene = scenes[0]
    start = time.perf_counter()
    for i in range(12):
        base = visuals.background(42, scene["chapter"], i / 12)
        visuals.draw_scene(base, scene, i / 12)
    elapsed = time.perf_counter() - start
    assert visuals.static_background.cache_info().currsize >= 1
    assert elapsed < 8.0, elapsed
    # 缺失引擎必须明确失败，不得生成伪造文件。强制指定未安装的 edge-tts。
    result = subprocess.run(["python3", "synthesize_voice.py", "--engine", "edge-tts"], capture_output=True, text=True)
    if not Path("/usr/bin/edge-tts").exists() and not Path("/usr/local/bin/edge-tts").exists():
        assert result.returncode == 3
        assert "未安装" in result.stderr
    print(f"code_ok visuals={len({s['visual'] for s in scenes})} max_title_px={max_title} 12frames={elapsed:.2f}s")

if __name__ == "__main__":
    main()
