from __future__ import annotations
import json, math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from visuals import W, H, FONT_BOLD, FONT_REGULAR, CHAPTER_COLORS


def ft(path, size):
    return ImageFont.truetype(path if Path(path).exists() else FONT_REGULAR, size)

def timestamp(seconds: float) -> str:
    total = int(seconds)
    return f"{total//60:02d}:{total%60:02d}"

def main():
    im = Image.new("RGB", (W, H), (6, 14, 34))
    d = ImageDraw.Draw(im, "RGBA")
    for y in range(H):
        t = y / H
        d.line((0, y, W, y), fill=(7 + int(12*t), 18 + int(22*t), 42 + int(38*t)))
    # 纯代码绘制的网络光点与轨迹
    nodes = []
    for i in range(24):
        a = i / 24 * math.tau
        r = 180 + (i % 4) * 45
        x = 960 + math.cos(a) * r
        y = 345 + math.sin(a) * r * .55
        nodes.append((x, y))
    for i, (x, y) in enumerate(nodes):
        for j in range(i + 1, len(nodes)):
            if (i * 3 + j) % 7 == 0:
                d.line((x, y, nodes[j][0], nodes[j][1]), fill=(75, 190, 255, 70), width=2)
    for i, (x, y) in enumerate(nodes):
        r = 5 + (i % 3) * 2
        d.ellipse((x-r, y-r, x+r, y+r), fill=(90, 218, 255, 190))
    # 左侧强调块与安全区内标题
    d.rounded_rectangle((76, 82, 1140, 610), radius=28, fill=(5, 16, 37, 170), outline=(89, 210, 255, 150), width=2)
    d.rounded_rectangle((112, 120, 320, 166), radius=22, fill=(77, 217, 255, 220))
    d.text((216, 143), "原创代码科普", anchor="mm", font=ft(FONT_REGULAR, 24), fill=(5, 21, 42))
    d.text((112, 218), "AI 发展历程", font=ft(FONT_BOLD, 72), fill=(246, 250, 255), stroke_width=2, stroke_fill=(0, 0, 0))
    d.text((112, 312), "从图灵测试到大模型时代", font=ft(FONT_BOLD, 43), fill=(120, 225, 255), stroke_width=1, stroke_fill=(0, 0, 0))
    d.line((116, 405, 720, 405), fill=(255, 200, 87, 220), width=6)
    d.text((116, 435), "1943  ·  1950  ·  1956  ·  2012  ·  2017  ·  2022+", font=ft(FONT_REGULAR, 23), fill=(210, 229, 242, 230))
    d.text((116, 520), "15 分钟时间线｜原创旁白｜代码生成画面", font=ft(FONT_REGULAR, 25), fill=(186, 205, 224, 230))
    im = im.filter(ImageFilter.GaussianBlur(radius=0.15))
    im.save("cover.png")

    scenes = json.loads(Path("scenes.json").read_text(encoding="utf-8"))
    chapters = {}
    for s in scenes:
        chapters.setdefault(s["chapter"], s)
    lines = [
        "# AI 发展历程：从图灵测试到大模型时代",
        "",
        "## 简介",
        "",
        "这是一部约 15 分钟的原创代码科普视频。我们沿着 1940 年代至 2026 年的时间线，回顾图灵测试、达特茅斯会议、专家系统、统计学习、深度学习、Transformer、预训练、多模态与 AI Agent。画面、动画、图表和背景氛围音均由 Python、numpy、Pillow 代码生成，图表中的数值仅用于表达示意趋势。",
        "",
        "视频中的配音稿与字幕为本项目原创文本。当前音轨是代码生成的低音量占位氛围音，发布前可以替换为已获授权的配乐和真实旁白。",
        "",
        "## 章节时间戳",
        "",
    ]
    for chapter, s in chapters.items():
        lines.append(f"- {timestamp(s['start'])} {s['chapter_title']}｜{s['title']}")
    lines += [
        "",
        "## 标签",
        "",
        "#人工智能 #AI发展史 #机器学习 #深度学习 #Transformer #大语言模型 #科普 #编程动画",
        "",
        "## 说明",
        "",
        "本片不使用外部图片、视频、音乐、扩散模型或复制的第三方文本。历史节点采用公认史实，示意图表已明确标注用途。欢迎在评论区分享你认为下一次关键转折会出现在哪里。",
    ]
    Path("bilibili-desc.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote cover.png and bilibili-desc.md")

if __name__ == "__main__":
    main()
