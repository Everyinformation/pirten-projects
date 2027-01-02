from __future__ import annotations
from functools import lru_cache
from pathlib import Path
import math
import random
from typing import Iterable

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1920, 1080
SAFE = (108, 81, 1812, 948)
FONT_REGULAR = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
FONT_BOLD = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
CHAPTER_COLORS = {
    1: (77, 217, 255), 2: (164, 123, 255), 3: (255, 200, 87),
    4: (255, 122, 144), 5: (102, 220, 170), 6: (90, 168, 255),
    7: (200, 130, 255), 8: (255, 170, 90), 9: (88, 224, 220), 10: (255, 226, 120),
}


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    path = FONT_BOLD if bold else FONT_REGULAR
    if not Path(path).exists():
        path = FONT_REGULAR if Path(FONT_REGULAR).exists() else FONT_BOLD
    return ImageFont.truetype(path, size=size)


def rgba(color, alpha=255):
    return tuple(color[:3]) + (alpha,)


def ease_out(progress: float) -> float:
    p = max(0.0, min(1.0, progress))
    return 1 - (1 - p) ** 3


def _ordered_box(box: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    x0, y0, x1, y1 = box
    x0, x1 = sorted((float(x0), float(x1)))
    y0, y1 = sorted((float(y0), float(y1)))
    if x1 <= x0:
        x1 = x0 + 1.0
    if y1 <= y0:
        y1 = y0 + 1.0
    return x0, y0, x1, y1


def safe_rounded_rectangle(draw: ImageDraw.ImageDraw, box, radius=0, **kwargs) -> None:
    x0, y0, x1, y1 = _ordered_box(tuple(box))
    width = x1 - x0
    height = y1 - y0
    # Pillow 实际要求 width >= 2*radius+2 且 height >= 2*radius+2。
    max_radius = min((width - 2.0) / 2.0, (height - 2.0) / 2.0)
    radius = min(float(radius), max_radius)
    if radius < 1.0:
        draw.rectangle((x0, y0, x1, y1), **kwargs)
    else:
        draw.rounded_rectangle((x0, y0, x1, y1), radius=radius, **kwargs)


def safe_rectangle(draw: ImageDraw.ImageDraw, box, **kwargs) -> None:
    draw.rectangle(_ordered_box(tuple(box)), **kwargs)


def safe_line(draw: ImageDraw.ImageDraw, coords, **kwargs) -> None:
    values = list(coords)
    if len(values) == 4 and values[0] == values[2] and values[1] == values[3]:
        values[2] = values[0] + 1.0
    draw.line(tuple(values), **kwargs)


@lru_cache(maxsize=32)
def static_background(seed: int, chapter: int) -> Image.Image:
    """缓存静态渐变、网格和粒子层，逐帧只复制缓存层。"""
    rng = random.Random(seed + chapter * 97)
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, W, dtype=np.float32)[None, :]
    base = np.zeros((H, W, 3), dtype=np.float32)
    base[:, :, 0] = 5 + 11 * (1 - y) + 4 * x
    base[:, :, 1] = 12 + 20 * (1 - y) + 5 * x
    base[:, :, 2] = 28 + 40 * (1 - y) + 9 * x
    glow = CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1])
    cx, cy = rng.uniform(.2, .8), rng.uniform(.18, .72)
    dist = ((x - cx) ** 2 + (y - cy) ** 2) / .35
    falloff = np.exp(-dist * 5)[:, :, None]
    base += falloff * np.array(glow, dtype=np.float32)[None, None, :] * .15
    arr = np.uint8(np.clip(base, 0, 255))
    image = Image.fromarray(arr, "RGB").convert("RGBA")
    decoration = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(decoration, "RGBA")
    for gx in range(0, W, 96):
        safe_line(draw, (gx, 0, gx, H), fill=(120, 180, 220, 15), width=1)
    for gy in range(0, H, 96):
        safe_line(draw, (0, gy, W, gy), fill=(120, 180, 220, 15), width=1)
    for _ in range(130):
        px = rng.randrange(40, W - 40)
        py = rng.randrange(40, H - 120)
        r = rng.choice((1, 1, 1, 2, 3))
        draw.ellipse((px-r, py-r, px+r, py+r), fill=(*glow, rng.randrange(14, 48)))
    return Image.alpha_composite(image, decoration)


def background(seed: int, chapter: int, progress: float = 0.0) -> Image.Image:
    image = static_background(seed, chapter).copy()
    draw = ImageDraw.Draw(image, "RGBA")
    color = CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1])
    x = 1570 + math.sin(progress * math.tau) * 130
    y = 650 + math.cos(progress * math.tau * .7) * 80
    radius = 80
    dim_color = tuple(int(c * 0.4 + b * 0.6) for c, b in zip(color, (10, 20, 42)))
    draw.ellipse((x-radius, y-radius, x+radius, y+radius), outline=dim_color, width=3)
    return image


def ken_burns(base: Image.Image, progress: float, strength: float = 0.025) -> Image.Image:
    """对缓存的静态层做轻微推近与平移，动态层仍由 draw_scene 重绘。"""
    zoom = 1.0 + max(0.0, min(1.0, progress)) * strength
    crop_w = max(2, int(W / zoom))
    crop_h = max(2, int(H / zoom))
    drift_x = int((W - crop_w) * (0.35 + 0.3 * math.sin(progress * math.tau)))
    drift_y = int((H - crop_h) * (0.35 + 0.2 * math.cos(progress * math.tau)))
    cropped = base.crop((drift_x, drift_y, drift_x + crop_w, drift_y + crop_h))
    return cropped.resize((W, H), Image.Resampling.BILINEAR)


def draw_progress(draw: ImageDraw.ImageDraw, chapter: int, scene_progress: float, title: str,
                  scene: dict | None = None) -> None:
    color = CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1])
    x0, y0, x1 = SAFE[0], 48, SAFE[2]
    safe_rounded_rectangle(draw, (x0, y0, x1, y0 + 7), radius=3, fill=(255, 255, 255, 38))
    safe_rounded_rectangle(draw, (x0, y0, x0 + (x1 - x0) * max(0.0, min(1.0, scene_progress)), y0 + 7), radius=3, fill=(*color, 220))
    draw.text((SAFE[0], 18), f"AI 发展历程  ·  {title}", font=font(25, True), fill=(230, 240, 250, 225))
    if scene:
        total = 915.0
        global_p = max(0.0, min(1.0, float(scene.get("start", 0)) / total))
        draw_global_timeline(draw, global_p, chapter, scene)


def draw_global_timeline(draw: ImageDraw.ImageDraw, global_progress: float, chapter: int, scene: dict) -> None:
    """全片底部时间轴与章节依赖弧，保证因果叙事可见但不压住字幕。"""
    y = H - 52
    x0, x1 = SAFE[0], SAFE[2]
    safe_line(draw, (x0, y, x1, y), fill=(190, 215, 235, 120), width=4)
    safe_line(draw, (x0, y, x0 + (x1-x0) * global_progress, y), fill=(*CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1]), 230), width=5)
    milestones = [(0.0, "1943"), (0.055, "1950"), (0.12, "1956"), (0.25, "反向传播"), (0.39, "ImageNet"), (0.52, "2017"), (0.67, "GPT"), (0.78, "ChatGPT"), (0.9, "Agent")]
    points = []
    for p, label in milestones:
        x = x0 + (x1-x0) * p
        points.append((x, y, label))
        draw.ellipse((x-7, y-7, x+7, y+7), fill=(226, 238, 248, 225))
        draw.text((x-28, y-34), label, font=font(15, True), fill=(178, 207, 229, 210))
    # 依赖弧线是结构图叙事元素，弧高很低以避开字幕区。
    for i in range(len(points)-1):
        x_a, _, _ = points[i]
        x_b, _, _ = points[i+1]
        if i % 2 == chapter % 2:
            mid = (x_a + x_b) / 2
            draw.arc((x_a, y-62-(i%3)*10, x_b, y+25), 180, 360, fill=(*CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1]), 80), width=2)
            safe_line(draw, (mid, y-30, mid+1, y-4), fill=(*CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1]), 70), width=1)


def draw_title(draw: ImageDraw.ImageDraw, title: str, chapter: int, subtitle: str | None = None) -> None:
    color = CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1])
    draw.text((SAFE[0], 112), title, font=font(58, True), fill=(245, 249, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0, 160))
    safe_line(draw, (SAFE[0], 186, SAFE[0] + 270, 186), fill=(*color, 235), width=5)
    if subtitle:
        draw.text((SAFE[0], 205), subtitle, font=font(27), fill=(187, 207, 227, 230))


def draw_chapter_card(draw: ImageDraw.ImageDraw, scene: dict, progress: float) -> None:
    if int(scene.get("id", "s00")[1:]) not in {1, 2, 6, 10, 14, 18, 22, 26, 31, 36}:
        return
    color = CHAPTER_COLORS.get(int(scene["chapter"]), CHAPTER_COLORS[1])
    alpha = int(170 * (1 - min(1.0, progress * 5)))
    safe_rounded_rectangle(draw, (SAFE[0], 245, SAFE[2], 345), radius=18, fill=(5, 18, 36, alpha), outline=(*color, max(30, alpha)), width=2)
    q = {
        1: "问题：今天的大模型从哪来？", 2: "问题：机器如何获得可计算的智能？", 3: "问题：规则能否覆盖开放世界？",
        4: "问题：多层网络怎样学习表示？", 5: "问题：数据如何改变泛化？", 6: "问题：规模为何带来复兴？",
        7: "问题：注意力如何连接远距离信息？", 8: "问题：预训练怎样变成通用接口？",
        9: "问题：模型如何进入环境与工具？", 10: "问题：能力增长怎样保持可验证？",
    }.get(int(scene["chapter"]), "")
    draw.text((SAFE[0]+28, 266), f"CHAPTER {scene['chapter']:02d}  ·  {scene['chapter_title']}", font=font(21, True), fill=(*color, max(40, alpha)))
    draw.text((SAFE[0]+28, 302), q, font=font(28, True), fill=(235, 244, 252, max(50, alpha)))


def draw_keyword(draw: ImageDraw.ImageDraw, bullets: Iterable[str], chapter: int, progress: float) -> None:
    color = CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1])
    labels = list(bullets)
    center_y = 475
    for i, label in enumerate(labels):
        size = 76 if i == 0 else 46
        f = font(size, True)
        box = draw.textbbox((0, 0), label, font=f)
        tw = box[2] - box[0]
        x = 960 - tw / 2 + math.sin(progress * 3 + i) * 16
        y = center_y + (i - (len(labels)-1)/2) * 104
        scale = min(1.0, ease_out(progress * 2 + .1))
        draw.text((x + 4, y + 4), label, font=f, fill=(0, 0, 0, 150))
        draw.text((x, y), label, font=f, fill=(*color, int(245 * scale)))


def draw_timeline(draw: ImageDraw.ImageDraw, bullets: Iterable[str], chapter: int, progress: float) -> None:
    color = CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1])
    x0, x1, y = 250, 1670, 470
    safe_line(draw, (x0, y, x1, y), fill=(210, 225, 240, 150), width=5)
    labels = list(bullets)
    for i, label in enumerate(labels):
        x = x0 + (x1 - x0) * i / max(1, len(labels)-1)
        draw.ellipse((x-15, y-15, x+15, y+15), fill=(*color, 230), outline=(255,255,255,200), width=2)
        tx = x - draw.textlength(label, font=font(30)) / 2
        draw.text((tx, y + 44 + (i % 2) * 50), label, font=font(30, True), fill=(230, 239, 249, 245))
        draw.text((x - 30, y - 70), str(i + 1), font=font(25, True), fill=(*color, 230))
    marker_x = x0 + (x1-x0) * ease_out(progress)
    draw.ellipse((marker_x-22, y-22, marker_x+22, y+22), outline=(*color, 255), width=4)


def draw_paper_card(draw: ImageDraw.ImageDraw, scene: dict, chapter: int, progress: float) -> None:
    color = CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1])
    citations = scene.get("citations") or []
    c = citations[0] if citations else {"author": "本项目", "year": "—", "venue": "原创示意", "title": ""}
    x, y, w, h = 250, 310, 1420, 310
    slide = (1 - ease_out(min(1, progress * 2))) * 120
    x += slide
    safe_rounded_rectangle(draw, (x, y, x+w, y+h), radius=22, fill=(12, 31, 58, 240), outline=(*color, 205), width=3)
    safe_rounded_rectangle(draw, (x+24, y+24, x+260, y+82), radius=12, fill=(*color, 205))
    draw.text((x+40, y+38), f"{c.get('year', '')}  ·  PAPER", font=font(24, True), fill=(7, 20, 40, 255))
    title = c.get("title", scene.get("title", ""))
    draw.multiline_text((x+34, y+105), title, font=font(38, True), fill=(246, 250, 255, 255), spacing=8)
    draw.text((x+34, y+210), f"{c.get('author', '')}  ·  {c.get('venue', '')}", font=font(26), fill=(190, 218, 238, 245))
    contribution = c.get("contribution") or f"为“{scene.get('bullets', ['原创证据卡'])[0]}”提供可核验的学术锚点。"
    draw.text((x+34, y+252), f"贡献  {contribution}", font=font(24), fill=(*color, 240))
    draw.text((x+w-520, y+h-34), f"引用：{c.get('author', '')}（{c.get('year', '')}）· {c.get('venue', '')}", font=font(17), fill=(165, 193, 216, 225))


def _chart_values(scene: dict):
    chart = scene.get("chart")
    if chart and chart.get("data"):
        return chart["data"], chart.get("title", "数据图表"), chart.get("unit", "")
    labels = list(scene.get("bullets", [])) or ["阶段1", "阶段2", "阶段3"]
    return [{"label": label, "value": v} for label, v in zip(labels, (24, 52, 78, 91))], "趋势图", "示意指数"


def draw_chart(draw: ImageDraw.ImageDraw, scene: dict, chapter: int, progress: float) -> None:
    color = CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1])
    values, title, unit = _chart_values(scene)
    x0, y0, x1, y1 = 250, 300, 1670, 720
    safe_rounded_rectangle(draw, (x0, y0, x1, y1), radius=24, fill=(9, 26, 51, 225), outline=(145, 181, 215, 120), width=2)
    draw.text((x0+34, y0+26), title, font=font(32, True), fill=(242, 248, 255, 245))
    source = (scene.get("chart") or {}).get("source", "示意，非实测")
    draw.text((x0+34, y1-42), f"来源：{source}", font=font(17), fill=(160, 190, 214, 220))
    top = max(float(v["value"]) for v in values) or 1.0
    log_scale = (scene.get("chart") or {}).get("scale") == "log10"
    transformed = [math.log10(max(1e-4, float(v["value"]))) if log_scale else float(v["value"]) for v in values]
    lo = min(0.0, min(transformed)); hi = max(transformed) or 1.0
    for i in range(5):
        frac = i / 4
        yy = y1 - 88 - frac * (y1-y0-145)
        safe_line(draw, (x0+90, yy, x1-45, yy), fill=(160, 190, 220, 35), width=1)
        tick = lo + (hi-lo) * frac
        label = f"{10**tick:.2g}" if log_scale else f"{tick:.0f}"
        draw.text((x0+22, yy-10), label, font=font(17), fill=(175, 195, 215, 180))
    step = (x1 - x0 - 155) / max(1, len(values))
    growth = ease_out(progress * 1.6)
    for i, item in enumerate(values):
        value = transformed[i]
        bh = max(4, (y1-y0-145) * ((value-lo)/(hi-lo or 1)) * growth)
        bx = x0 + 115 + i * step
        safe_rounded_rectangle(draw, (bx, y1-70-bh, bx+min(130, step-32), y1-70), radius=10, fill=(*color, 195))
        shown = item["value"] if progress > .55 else round(float(item["value"]) * growth, 1)
        draw.text((bx, y1-94-bh), f"{shown:g}", font=font(20, True), fill=(239, 247, 255, 240))
        draw.text((bx, y1-42), str(item["label"])[:8], font=font(20), fill=(226, 237, 247, 230))
    if log_scale:
        draw.text((x1-260, y0+30), "对数轴 · 参数量", font=font(20, True), fill=(*color, 240))
    elif scene.get("chart"):
        draw.text((x1-240, y0+30), unit, font=font(20, True), fill=(*color, 240))


def draw_formal_neuron(draw: ImageDraw.ImageDraw, color, progress):
    cx, cy = 960, 470
    inputs = [(450, 330), (450, 470), (450, 610)]
    for i, (x, y) in enumerate(inputs):
        safe_line(draw, (x+52, y, cx-86, cy), fill=(*color, 150), width=4)
        draw.text((x-10, y-18), f"x{i+1}", font=font(27, True), fill=(233, 245, 255, 240))
        draw.text(((x+cx-86)//2-20, (y+cy)//2-28), f"w{i+1}", font=font(20), fill=(*color, 220))
        draw.ellipse((x-30, y-30, x+30, y+30), fill=(12, 40, 68, 235), outline=(*color, 210), width=3)
    draw.ellipse((cx-86, cy-86, cx+86, cy+86), fill=(*color, 170), outline=(245,250,255,220), width=4)
    draw.text((cx-55, cy-22), "Σ + f", font=font(31, True), fill=(8, 20, 40, 255))
    safe_line(draw, (cx+86, cy, 1430, cy), fill=(*color, 180), width=4)
    draw.text((1460, cy-24), "y", font=font(34, True), fill=(243, 249, 255, 245))


def draw_perceptron_xor(draw, color, progress):
    labels = [("0,0", 520, 400, False), ("0,1", 520, 560, True), ("1,0", 720, 400, True), ("1,1", 720, 560, False)]
    for label, x, y, on in labels:
        draw.ellipse((x-35, y-35, x+35, y+35), fill=(*color, 210 if on else 55), outline=(235,245,255,210), width=3)
        draw.text((x-28, y-15), label, font=font(21, True), fill=(8, 20, 40, 255) if on else (230,240,250,220))
    safe_line(draw, (470, 660, 820, 330), fill=(255, 130, 150, 220), width=4)
    draw.text((870, 445), "单条直线无法分开 XOR", font=font(34, True), fill=(255, 180, 190, 245))
    draw.text((870, 505), "Minsky & Papert 1969", font=font(22), fill=(185, 207, 225, 230))


def draw_backprop(draw, color, progress):
    layers = [[(460, 400), (460, 560)], [(800, 350), (800, 470), (800, 590)], [(1170, 460)]]
    for li, layer in enumerate(layers):
        for x, y in layer:
            for nx, ny in (layers[li+1] if li+1 < len(layers) else []):
                safe_line(draw, (x, y, nx, ny), fill=(*color, 80), width=3)
    for li, layer in enumerate(layers):
        for ni, (x, y) in enumerate(layer):
            draw.ellipse((x-28, y-28, x+28, y+28), fill=(*color, 200), outline=(245,250,255,200), width=2)
            draw.text((x-10, y-13), str(ni+1), font=font(18, True), fill=(8,20,40,255))
    shift = ease_out(progress) * 560
    safe_line(draw, (1250-shift, 700, 470, 700), fill=(255, 185, 100, 210), width=5)
    draw.polygon([(470,700),(500,687),(500,713)], fill=(255,185,100,210))
    draw.text((610, 730), "误差梯度反向流动  ·  ∂L/∂w", font=font(27, True), fill=(255, 205, 140,240))


def draw_cnn(draw, color, progress):
    stages = [(330, 390, 210, 180, "像素"), (650, 420, 190, 150, "边缘"), (960, 450, 170, 120, "纹理"), (1260, 480, 150, 95, "物体")]
    for i, (x, y, w, h, label) in enumerate(stages):
        safe_rounded_rectangle(draw, (x, y, x+w, y+h), radius=12, fill=(*color, 80+i*30), outline=(*color, 210), width=3)
        for k in range(3):
            safe_line(draw, (x+18, y+30+k*38, x+w-18, y+30+k*38), fill=(240,250,255,70), width=2)
        draw.text((x+15, y+h+20), label, font=font(26, True), fill=(238,247,255,235))
        if i < len(stages)-1:
            safe_line(draw, (x+w+15, y+h//2, stages[i+1][0]-15, stages[i+1][1]+stages[i+1][3]//2), fill=(*color, 160), width=4)
    draw.text((330, 700), "卷积与池化逐层扩大感受野", font=font(29, True), fill=(*color, 240))


def draw_attention(draw, color, progress):
    x0, y0, cell = 480, 340, 62
    n = 8
    for r in range(n):
        for c in range(n):
            val = (math.sin((r+1)*(c+2)) + 1) / 2
            alpha = int(35 + 190 * val * ease_out(progress*1.5))
            safe_rectangle(draw, (x0+c*cell, y0+r*cell, x0+(c+1)*cell-3, y0+(r+1)*cell-3), fill=(*color, alpha))
    for i, token in enumerate(["我", "们", "看", "见", "一", "条", "因", "果"]):
        draw.text((x0+i*cell+17, y0-42), token, font=font(24, True), fill=(240,248,255,240))
        draw.text((x0-42, y0+i*cell+17), token, font=font(24, True), fill=(240,248,255,240))
    draw.text((1040, 430), "注意力权重热力图", font=font(36, True), fill=(242,248,255,245))
    draw.text((1040, 490), "每个位置动态选择相关上下文", font=font(24), fill=(*color,240))


def draw_transformer(draw, color, progress):
    x, y, w, h = 650, 315, 620, 390
    safe_rounded_rectangle(draw, (x, y, x+w, y+h), radius=20, fill=(13,35,65,220), outline=(*color,220), width=3)
    blocks = [("多头注意力", y+40), ("残差 + 归一化", y+130), ("前馈网络", y+220), ("残差 + 归一化", y+310)]
    for label, yy in blocks:
        safe_rounded_rectangle(draw, (x+45, yy, x+w-45, yy+55), radius=10, fill=(*color, 110), outline=(235,245,255,120), width=2)
        draw.text((x+75, yy+12), label, font=font(25, True), fill=(242,248,255,245))
    draw.text((1320, 475), "Transformer block", font=font(34, True), fill=(*color,245))
    draw.text((1320, 525), "堆叠后形成可扩展骨架", font=font(25), fill=(190,215,235,235))


def draw_rlhf(draw, color, progress):
    labels = [("1 监督微调", 350), ("2 人类偏好排序", 800), ("3 奖励优化", 1250)]
    for i, (label, x) in enumerate(labels):
        safe_rounded_rectangle(draw, (x, 410, x+300, 560), radius=16, fill=(*color, 125), outline=(*color,220), width=3)
        draw.text((x+28, 455), label, font=font(26, True), fill=(242,248,255,245))
        if i < 2:
            safe_line(draw, (x+320, 485, x+420, 485), fill=(240,245,255,180), width=4)
            draw.polygon([(x+420,485),(x+395,470),(x+395,500)], fill=(240,245,255,180))
    draw.text((530, 650), "偏好数据把基础模型变成可用的交互系统", font=font(29, True), fill=(*color,240))


def draw_agent(draw, color, progress):
    cx, cy = 970, 485
    draw.ellipse((cx-100, cy-100, cx+100, cy+100), fill=(*color, 150), outline=(245,250,255,220), width=4)
    draw.text((cx-65, cy-22), "Agent", font=font(32, True), fill=(8,20,40,255))
    nodes = [(480, 350, "目标"), (480, 620, "工具"), (1450, 350, "环境"), (1450, 620, "反馈")]
    for x, y, label in nodes:
        safe_rounded_rectangle(draw, (x-90, y-42, x+90, y+42), radius=12, fill=(13,35,65,225), outline=(*color,190), width=3)
        draw.text((x-48, y-17), label, font=font(25, True), fill=(239,247,255,240))
        safe_line(draw, (cx + (100 if x > cx else -100), cy, x + (-90 if x > cx else 90), y), fill=(*color,150), width=4)
    draw.arc((cx-250, cy-250, cx+250, cy+250), 20, 340, fill=(*color,210), width=4)
    draw.text((735, 775), "规划 → 调用 → 观察 → 再规划", font=font(28, True), fill=(*color,240))


def draw_structure(draw: ImageDraw.ImageDraw, scene: dict, chapter: int, progress: float) -> None:
    color = CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1])
    sid = int(scene.get("id", "s00")[1:])
    if sid == 2:
        draw_formal_neuron(draw, color, progress)
    elif sid == 5:
        draw_perceptron_xor(draw, color, progress)
    elif sid == 11:
        draw_backprop(draw, color, progress)
    elif sid == 21:
        draw_cnn(draw, color, progress)
    elif sid == 23:
        draw_compare(draw, scene.get("bullets", []), chapter, progress)
    elif sid == 25:
        draw_transformer(draw, color, progress)
    elif sid == 28:
        draw_rlhf(draw, color, progress)
    elif sid == 33:
        draw_agent(draw, color, progress)
    else:
        draw_attention(draw, color, progress)


def draw_cards(draw: ImageDraw.ImageDraw, bullets: Iterable[str], chapter: int, progress: float) -> None:
    color = CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1])
    labels = list(bullets)
    n = max(1, len(labels))
    card_w, card_h, gap = 390, 250, 34
    total = card_w * n + gap * (n-1)
    x0 = (W - total) / 2
    for i, label in enumerate(labels):
        x = x0 + i * (card_w + gap)
        y = 375 + math.sin(progress * 2 + i) * 10
        safe_rounded_rectangle(draw, (x, y, x+card_w, y+card_h), radius=20, fill=(18, 37, 66, 225), outline=(*color, 180), width=3)
        draw.ellipse((x+28, y+30, x+82, y+84), fill=(*color, 220))
        draw.text((x+55, y+40), str(i+1), anchor="mm", font=font(23, True), fill=(8, 20, 40, 255))
        draw.multiline_text((x+28, y+120), label, font=font(33, True), fill=(243, 248, 255, 255), spacing=8)


def draw_compare(draw: ImageDraw.ImageDraw, bullets: Iterable[str], chapter: int, progress: float) -> None:
    color = CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1])
    labels = list(bullets)
    for side, x in enumerate((220, 1030)):
        safe_rounded_rectangle(draw, (x, 350, x+670, 690), radius=22, fill=(15, 35, 65, 225), outline=(*color, 180), width=3)
        heading = "联结主义" if side == 0 else "符号主义"
        draw.text((x+36, 385), heading, font=font(38, True), fill=(*color, 245))
        for i in range(3):
            label = labels[(side*2+i) % len(labels)] if labels else "能力边界"
            draw.ellipse((x+45, 480+i*65, x+61, 496+i*65), fill=(*color, 220))
            draw.text((x+82, 465+i*65), label, font=font(28), fill=(230, 241, 250, 235))
    safe_line(draw, (890, 520, 1030, 520), fill=(240,245,255,140), width=4)
    draw.text((810, 550), "互补", font=font(26, True), fill=(235,245,255,220))


def draw_subtitle(base: Image.Image, text: str) -> Image.Image:
    if not text:
        return base
    draw = ImageDraw.Draw(base, "RGBA")
    lines = text.split("\n")
    f = font(35, False)
    widths = [draw.textbbox((0,0), line, font=f, stroke_width=2)[2] for line in lines]
    box_w = min(1540, max(widths) + 60)
    box_h = len(lines) * 50 + 28
    x = (W-box_w)//2
    y = H - 155 - box_h
    safe_rounded_rectangle(draw, (x, y, x+box_w, y+box_h), radius=14, fill=(3, 11, 25, 215), outline=(130, 170, 200, 120), width=2)
    yy = y + 13
    for line in lines:
        bbox = draw.textbbox((0,0), line, font=f, stroke_width=2)
        tw = bbox[2]-bbox[0]
        draw.text(((W-tw)//2, yy), line, font=f, fill=(250, 252, 255, 255), stroke_width=2, stroke_fill=(4, 9, 18, 255))
        yy += 50
    return base


def draw_scene(base: Image.Image, scene: dict, progress: float) -> Image.Image:
    image = base.copy()
    draw = ImageDraw.Draw(image, "RGBA")
    chapter = int(scene["chapter"])
    draw_progress(draw, chapter, progress, scene["chapter_title"], scene)
    draw_title(draw, scene["title"], chapter)
    draw_chapter_card(draw, scene, progress)
    visual = scene.get("visual", "keyword")
    bullets = scene.get("bullets", [])
    if scene.get("evidence") == "paper_card" and scene.get("citations"):
        draw_paper_card(draw, scene, chapter, progress)
    elif visual == "timeline":
        draw_timeline(draw, bullets, chapter, progress)
    elif visual == "chart":
        draw_chart(draw, scene, chapter, progress)
    elif visual == "network":
        draw_structure(draw, scene, chapter, progress)
    elif visual in {"compare", "table"}:
        draw_compare(draw, bullets, chapter, progress)
    elif visual == "person":
        draw_paper_card(draw, scene, chapter, progress)
    elif visual == "cards":
        draw_cards(draw, bullets, chapter, progress)
    else:
        draw_keyword(draw, bullets, chapter, progress)
    # 右下角小字引用层，始终避开字幕条与底部时间轴。
    citations = scene.get("citations") or []
    if citations:
        c = citations[0]
        cite = f"[{c.get('author','')} {c.get('year','')}, {c.get('venue','')}]"
        draw.text((SAFE[2]-draw.textlength(cite, font=font(16)), H-118), cite, font=font(16), fill=(170, 198, 220, 205))
    return image
