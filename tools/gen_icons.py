#!/usr/bin/env python3
"""生成传统 mipmap PNG 图标（API 24-25 使用；API 26+ 使用自适应矢量图标）。"""
from PIL import Image, ImageDraw
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}


def make_icon(size: int) -> Image.Image:
    S = 8  # 超采样倍数
    W = size * S
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # 圆角方形底
    radius = int(W * 0.235)
    d.rounded_rectangle([0, 0, W - 1, W - 1], radius=radius, fill=(16, 25, 21, 255))

    # 内侧柔光圆盘
    pad = int(W * 0.085)
    d.ellipse([pad, pad, W - pad, W - pad], fill=(25, 39, 33, 255))

    # C 形弧线（开口朝右）
    cx, cy = W * 0.5, W * 0.5
    r = W * 0.255
    width = max(2, int(W * 0.082))
    bbox = [cx - r, cy - r, cx + r, cy + r]
    d.arc(bbox, start=42, end=318, fill=(189, 223, 144, 255), width=width)
    # 给弧线两端加圆头
    import math
    for ang in (42, 318):
        a = math.radians(ang)
        px, py = cx + r * math.cos(a), cy + r * math.sin(a)
        rr = width / 2
        d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=(189, 223, 144, 255))

    # 右侧圆点
    dr = W * 0.068
    dx = cx + r * 0.98
    d.ellipse([dx - dr, cy - dr, dx + dr, cy + dr], fill=(243, 248, 236, 255))

    # 右下角两条小柱（成绩条，呼应“看板”，位于 C 开口下方，避免压到弧线）
    bw = W * 0.044
    gap = W * 0.034
    base_y = W * 0.815
    x0 = W * 0.60
    for i, hgt in enumerate((0.065, 0.10)):
        x = x0 + i * (bw + gap)
        d.rounded_rectangle([x, base_y - W * hgt, x + bw, base_y], radius=bw * 0.45,
                            fill=(127, 224, 196, 255) if i == 0 else (134, 189, 245, 255))

    return img.resize((size, size), Image.LANCZOS)


def main():
    for name, size in SIZES.items():
        folder = os.path.join(ROOT, "res", "mipmap-" + name)
        os.makedirs(folder, exist_ok=True)
        icon = make_icon(size)
        icon.save(os.path.join(folder, "ic_launcher.png"))
        print("wrote", os.path.join(folder, "ic_launcher.png"), size)


if __name__ == "__main__":
    main()