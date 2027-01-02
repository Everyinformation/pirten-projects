from __future__ import annotations
from functools import lru_cache
from pathlib import Path
import math
import random
from typing import Iterable

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1280, 720
SAFE = (72, 54, 1208, 628)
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


@lru_cache(maxsize=16)
def static_background(seed: int, chapter: int) -> Image.Image:
    """缓存静态渐变、网格和粒子层，场景帧只复制这一层。"""
    rng = random.Random(seed + chapter * 97)
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, W, dtype=np.float32)[None, :]
    base = np.zeros((H, W, 3), dtype=np.float32)
    base[:, :, 0] = 7 + 10 * (1 - y) + 3 * x
    base[:, :, 1] = 13 + 18 * (1 - y) + 4 * x
    base[:, :, 2] = 31 + 36 * (1 - y) + 8 * x
    glow = CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1])
    cx, cy = rng.uniform(.2, .8), rng.uniform(.18, .72)
    dist = ((x - cx) ** 2 + (y - cy) ** 2) / .35
    falloff = np.exp(-dist * 5)[:, :, None]
    base += falloff * np.array(glow, dtype=np.float32)[None, None, :] * .15
    arr = np.uint8(np.clip(base, 0, 255))
    image = Image.fromarray(arr, "RGB").convert("RGBA")
    decoration = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(decoration, "RGBA")
    # 标题安全区外的细网格，提升科技感但保持低对比
    for gx in range(0, W, 64):
        draw.line((gx, 0, gx, H), fill=(120, 180, 220, 16), width=1)
    for gy in range(0, H, 64):
        draw.line((0, gy, W, gy), fill=(120, 180, 220, 16), width=1)
    for _ in range(80):
        px = rng.randrange(30, W - 30)
        py = rng.randrange(30, H - 100)
        r = rng.choice((1, 1, 1, 2))
        draw.ellipse((px-r, py-r, px+r, py+r), fill=(*glow, rng.randrange(18, 54)))
    return Image.alpha_composite(image, decoration)


def background(seed: int, chapter: int, progress: float = 0.0) -> Image.Image:
    image = static_background(seed, chapter).copy()
    draw = ImageDraw.Draw(image, "RGBA")
    color = CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1])
    # 装饰圆固定在右下安全区，使用小尺寸低对比描边，避免遮挡标题和字幕。
    x = 1050 + math.sin(progress * math.tau) * 90
    y = 430 + math.cos(progress * math.tau * .7) * 55
    radius = 54
    dim_color = tuple(int(c * 0.4 + b * 0.6) for c, b in zip(color, (10, 20, 42)))
    draw.ellipse((x-radius, y-radius, x+radius, y+radius), outline=dim_color, width=2)
    return image


def draw_progress(draw: ImageDraw.ImageDraw, chapter: int, scene_progress: float, title: str) -> None:
    color = CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1])
    x0, y0, x1 = SAFE[0], 35, SAFE[2]
    draw.rounded_rectangle((x0, y0, x1, y0 + 5), radius=2, fill=(255, 255, 255, 40))
    draw.rounded_rectangle((x0, y0, x0 + (x1 - x0) * max(0.0, min(1.0, scene_progress)), y0 + 5), radius=2, fill=(*color, 220))
    draw.text((SAFE[0], 15), f"AI 发展历程  ·  {title}", font=font(19, True), fill=(230, 240, 250, 220))


def draw_title(draw: ImageDraw.ImageDraw, title: str, chapter: int, subtitle: str | None = None) -> None:
    color = CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1])
    draw.text((SAFE[0], 86), title, font=font(42, True), fill=(245, 249, 255, 255), stroke_width=1, stroke_fill=(0, 0, 0, 150))
    draw.line((SAFE[0], 143, SAFE[0] + 210, 143), fill=(*color, 230), width=4)
    if subtitle:
        draw.text((SAFE[0], 158), subtitle, font=font(21), fill=(187, 207, 227, 230))


def draw_keyword(draw: ImageDraw.ImageDraw, bullets: Iterable[str], chapter: int, progress: float) -> None:
    color = CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1])
    labels = list(bullets)
    center_y = 350
    for i, label in enumerate(labels):
        size = 57 if i == 0 else 35
        f = font(size, True)
        box = draw.textbbox((0, 0), label, font=f)
        tw = box[2] - box[0]
        x = 640 - tw / 2 + math.sin(progress * 3 + i) * 10
        y = center_y + (i - (len(labels)-1)/2) * 78
        draw.text((x + 3, y + 3), label, font=f, fill=(0, 0, 0, 140))
        draw.text((x, y), label, font=f, fill=(*color, 245))


def draw_timeline(draw: ImageDraw.ImageDraw, bullets: Iterable[str], chapter: int, progress: float) -> None:
    color = CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1])
    x0, x1, y = 125, 1155, 365
    draw.line((x0, y, x1, y), fill=(210, 225, 240, 150), width=4)
    labels = list(bullets)
    for i, label in enumerate(labels):
        x = x0 + (x1 - x0) * i / max(1, len(labels)-1)
        draw.ellipse((x-12, y-12, x+12, y+12), fill=(*color, 230), outline=(255,255,255,200), width=2)
        tx = x - draw.textlength(label, font=font(23)) / 2
        draw.text((tx, y + 34 + (i % 2) * 36), label, font=font(23, True), fill=(230, 239, 249, 245))
        draw.text((x - 25, y - 56), str(i + 1), font=font(21, True), fill=(*color, 230))
    marker_x = x0 + (x1-x0) * progress
    draw.ellipse((marker_x-18, y-18, marker_x+18, y+18), outline=(*color, 255), width=3)


def draw_cards(draw: ImageDraw.ImageDraw, bullets: Iterable[str], chapter: int, progress: float) -> None:
    color = CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1])
    labels = list(bullets)
    n = len(labels)
    card_w = min(280, 980 // max(1, n))
    gap = 24
    total = card_w * n + gap * (n-1)
    x0 = (W - total) / 2
    for i, label in enumerate(labels):
        x = x0 + i * (card_w + gap)
        y = 270 + math.sin(progress * 2 + i) * 7
        draw.rounded_rectangle((x, y, x+card_w, y+190), radius=18, fill=(18, 37, 66, 225), outline=(*color, 180), width=2)
        draw.ellipse((x+22, y+24, x+62, y+64), fill=(*color, 220))
        draw.text((x+38, y+31), str(i+1), anchor="mm", font=font(20, True), fill=(8, 20, 40, 255))
        draw.multiline_text((x+22, y+88), label, font=font(27, True), fill=(243, 248, 255, 255), spacing=8)


def draw_chart(draw: ImageDraw.ImageDraw, bullets: Iterable[str], chapter: int, progress: float) -> None:
    color = CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1])
    x0, y0, x1, y1 = 175, 235, 1115, 515
    draw.rounded_rectangle((x0, y0, x1, y1), radius=18, fill=(9, 26, 51, 180), outline=(145, 181, 215, 100), width=2)
    for i in range(5):
        y = y1 - i * (y1-y0)/4
        draw.line((x0+50, y, x1-30, y), fill=(160, 190, 220, 35), width=1)
        draw.text((x0+12, y-10), str(i*25), font=font(16), fill=(175, 195, 215, 180))
    values = [18, 32, 45, 68, 87]
    labels = list(bullets)
    step = (x1 - x0 - 100) / len(values)
    for i, value in enumerate(values):
        bx = x0 + 70 + i * step
        bh = (y1-y0-55) * value / 100
        draw.rounded_rectangle((bx, y1-25-bh, bx+70, y1-25), radius=8, fill=(*color, 195))
        label = labels[i % len(labels)] if labels else f"阶段{i+1}"
        draw.text((bx-5, y1-5), label[:5], font=font(17), fill=(226, 237, 247, 230))
    draw.text((x1-155, y0+20), "示意趋势", font=font(19, True), fill=(*color, 240))


def draw_network(draw: ImageDraw.ImageDraw, bullets: Iterable[str], chapter: int, progress: float) -> None:
    color = CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1])
    rng = random.Random(chapter * 100 + 8)
    nodes = []
    for i in range(12):
        angle = i / 12 * math.tau + progress * .25
        radius = 155 + (i % 3) * 32
        x = 640 + math.cos(angle) * radius
        y = 370 + math.sin(angle) * radius * .58
        nodes.append((x, y))
    for i, (x, y) in enumerate(nodes):
        for j in range(i+1, len(nodes)):
            if (i+j) % 4 == 0:
                draw.line((x, y, nodes[j][0], nodes[j][1]), fill=(*color, 65), width=2)
    for i, (x, y) in enumerate(nodes):
        r = 13 if i else 28
        draw.ellipse((x-r, y-r, x+r, y+r), fill=(*color, 205 if i else 245), outline=(240, 250, 255, 210), width=2)
    draw.text((590, 340), "AI", font=font(28, True), fill=(8, 20, 40, 255))
    labels = list(bullets)
    for i, label in enumerate(labels):
        draw.rounded_rectangle((95, 245+i*78, 345, 300+i*78), radius=10, fill=(11, 34, 62, 220), outline=(*color, 130), width=2)
        draw.text((115, 260+i*78), label, font=font(24, True), fill=(235, 245, 255, 245))


def draw_compare(draw: ImageDraw.ImageDraw, bullets: Iterable[str], chapter: int, progress: float) -> None:
    color = CHAPTER_COLORS.get(chapter, CHAPTER_COLORS[1])
    labels = list(bullets)
    for side, x in enumerate((140, 675)):
        draw.rounded_rectangle((x, 240, x+465, 500), radius=16, fill=(15, 35, 65, 225), outline=(*color, 180), width=2)
        heading = "学习" if side == 0 else "规则"
        draw.text((x+28, 265), heading, font=font(31, True), fill=(*color, 245))
        for i in range(3):
            label = labels[(side*2+i) % len(labels)] if labels else "能力边界"
            draw.ellipse((x+34, 335+i*48, x+46, 347+i*48), fill=(*color, 220))
            draw.text((x+62, 326+i*48), label, font=font(22), fill=(230, 241, 250, 235))


def draw_subtitle(base: Image.Image, text: str) -> Image.Image:
    if not text:
        return base
    draw = ImageDraw.Draw(base, "RGBA")
    lines = text.split("\n")
    f = font(27, False)
    widths = [draw.textbbox((0,0), line, font=f, stroke_width=2)[2] for line in lines]
    box_w = min(1090, max(widths) + 44)
    box_h = len(lines) * 39 + 20
    x = (W-box_w)//2
    y = H - 83 - box_h
    draw.rounded_rectangle((x, y, x+box_w, y+box_h), radius=12, fill=(3, 11, 25, 205), outline=(130, 170, 200, 100), width=1)
    yy = y + 10
    for line in lines:
        bbox = draw.textbbox((0,0), line, font=f, stroke_width=2)
        tw = bbox[2]-bbox[0]
        draw.text(((W-tw)//2, yy), line, font=f, fill=(250, 252, 255, 255), stroke_width=2, stroke_fill=(4, 9, 18, 255))
        yy += 39
    return base


def draw_scene(base: Image.Image, scene: dict, progress: float) -> Image.Image:
    image = base.copy()
    # 组件位置均在安全区内，直接绘制可避免逐帧全画布 alpha 合成。
    draw = ImageDraw.Draw(image, "RGBA")
    chapter = int(scene["chapter"])
    draw_progress(draw, chapter, progress, scene["chapter_title"])
    draw_title(draw, scene["title"], chapter)
    visual = scene.get("visual", "keyword")
    bullets = scene.get("bullets", [])
    if visual == "timeline":
        draw_timeline(draw, bullets, chapter, progress)
    elif visual == "cards" or visual == "person":
        draw_cards(draw, bullets, chapter, progress)
    elif visual == "chart":
        draw_chart(draw, bullets, chapter, progress)
    elif visual == "network":
        draw_network(draw, bullets, chapter, progress)
    elif visual == "compare" or visual == "table":
        draw_compare(draw, bullets, chapter, progress)
    else:
        draw_keyword(draw, bullets, chapter, progress)
    return image
