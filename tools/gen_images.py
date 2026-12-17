# -*- coding: utf-8 -*-
"""
为「中文听说课堂」生成视觉素材：
  - 背景图（柔焦网格渐变 + 声波/同心圆细纹），用于玻璃拟态底衬
  - 课程封面、情景任务封面
  - 徽章 SVG、噪点纹理
设计取向：简约、低饱和、柔和光晕，够"脏"才不会显得塑料，
并保证玻璃卡片（半透明白）压上去之后文字依然清晰。
"""
import os
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(BASE, "assets", "img")


def smooth_noise(h, w, cells_y, cells_x, rng):
    small = rng.random((cells_y, cells_x)).astype(np.float32)
    img = Image.fromarray((small * 255).astype(np.uint8), "L").resize((w, h), Image.BICUBIC)
    return np.asarray(img, dtype=np.float32) / 255.0


def hex2rgb(s):
    s = s.lstrip("#")
    return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32) / 255.0


def mesh(w, h, base, blobs, seed=1, warp=0.11, grain=2.4, vignette=0.16, light_boost=0.0):
    """blobs: list of (cx, cy, rx, ry, color, strength) —— 坐标与半径均为 0~1 归一化"""
    rng = np.random.default_rng(seed)
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
    xn = X / w
    yn = Y / h

    wx = (smooth_noise(h, w, 4, 5, rng) - 0.5) * 2.0 * warp
    wy = (smooth_noise(h, w, 5, 4, rng) - 0.5) * 2.0 * warp
    px = xn + wx
    py = yn + wy

    wsum = np.full((h, w), 0.12, dtype=np.float32)
    csum = np.zeros((h, w, 3), dtype=np.float32)
    csum += hex2rgb(base) * 0.12

    for (cx, cy, rx, ry, color, strength) in blobs:
        dx = (px - cx) / rx
        dy = (py - cy) / ry
        d2 = dx * dx + dy * dy
        wgt = np.exp(-d2 * 1.45).astype(np.float32) * strength
        wsum += wgt
        csum += wgt[:, :, None] * hex2rgb(color)[None, None, :]

    img = csum / wsum[:, :, None]

    # 大尺度明暗，制造"有厚度"的光
    shade = smooth_noise(h, w, 6, 8, rng)
    img *= (1.0 + 0.10 * (shade - 0.5))[:, :, None]
    shade2 = smooth_noise(h, w, 14, 18, rng)
    img *= (1.0 + 0.045 * (shade2 - 0.5))[:, :, None]

    if light_boost:
        img = img + (1.0 - img) * light_boost

    # 暗角
    if vignette:
        r = np.sqrt(((xn - 0.5) * 1.02) ** 2 + ((yn - 0.5) * 1.02) ** 2) / 0.72
        v = np.clip(1.0 - vignette * np.clip(r, 0, 1.4) ** 2.1, 0, 1).astype(np.float32)
        img *= v[:, :, None]

    # 胶片颗粒（顺便消除 8bit 渐变色带）
    img = img * 255.0
    img += rng.normal(0, grain, (h, w, 1)).astype(np.float32)
    return np.clip(img, 0, 255).astype(np.uint8)


def rings(w, h, cx, cy, rmax, n, color, alpha=26, width=2, blur=None, squash=1.0):
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for i in range(1, n + 1):
        r = rmax * i / n
        a = int(alpha * (1.0 - 0.55 * i / n))
        d.ellipse([cx - r, cy - r * squash, cx + r, cy + r * squash],
                  outline=tuple(color) + (a,), width=width)
    ov = ov.filter(ImageFilter.GaussianBlur(width * 1.3 if blur is None else blur))
    return ov


def wave(w, h, y, amp, cycles, color, alpha=30, width=2, phase=0.0):
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    pts = []
    n = int(w)
    for i in range(n + 1):
        t = i / n
        env = math.sin(math.pi * t) ** 1.6
        v = math.sin(t * cycles * 2 * math.pi + phase) * amp * env
        pts.append((i, y + v))
    d.line(pts, fill=tuple(color) + (alpha,), width=width, joint="curve")
    return ov.filter(ImageFilter.GaussianBlur(0.8))


def arcset(w, h, cx, cy, r0, r1, color, alpha=40, width=2, a0=200, a1=340):
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    steps = 7
    for i in range(steps):
        r = r0 + (r1 - r0) * i / (steps - 1)
        a = int(alpha * (1 - 0.6 * i / steps))
        d.arc([cx - r, cy - r, cx + r, cy + r], a0, a1, fill=tuple(color) + (a,), width=width)
    return ov


def save(arr, path, motif=None, quality=82, blur=0.0):
    im = Image.fromarray(arr).convert("RGB")
    if motif:
        im = Image.alpha_composite(im.convert("RGBA"), motif).convert("RGB")
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    im.save(path, quality=quality, optimize=True, progressive=True)
    print("  ->", os.path.basename(path), im.size, f"{os.path.getsize(path) // 1024}KB")


# ---------------------------------------------------------------- 调色板
INK = "#0d1524"
TEAL_D = "#14505c"
JADE = "#7cb8ad"
SAND = "#e9dcc6"
PEACH = "#f0cbb6"
PERI = "#bcc4e9"
CREAM = "#f7f4ee"
CORAL = "#e3775f"
VIOLET = "#a99ed4"
SAGE = "#b9cbb4"


def build_backgrounds():
    print("背景图：")

    # 入口页 / 主视觉：墨蓝 + 青 + 暖砂，深色，压住大字
    h, w = 1500, 2400
    arr = mesh(w, h, INK, [
        (0.18, 0.16, 0.62, 0.52, "#1b3a52", 1.25),
        (0.86, 0.24, 0.55, 0.48, TEAL_D, 1.15),
        (0.62, 0.94, 0.70, 0.55, "#0a2430", 1.0),
        (0.10, 0.88, 0.46, 0.42, "#c99a6d", 0.62),
        (0.94, 0.78, 0.36, 0.40, JADE, 0.42),
        (0.44, 0.48, 0.40, 0.34, "#254a63", 0.55),
    ], seed=11, vignette=0.30)
    m = Image.alpha_composite(
        rings(w, h, int(w * 0.80), int(h * 0.30), 760, 9, (210, 232, 228), alpha=20, width=2),
        wave(w, h, int(h * 0.80), 46, 5.5, (200, 228, 222), alpha=22, width=2, phase=1.1))
    save(arr, os.path.join(IMG, "bg", "hero.jpg"), m, quality=80)

    # 学生端：奶白 + 柔桃 + 青，压低黄味，让白玻璃在上面更干净
    arr = mesh(w, h, "#e9e6e1", [
        (0.12, 0.10, 0.62, 0.52, "#d8c4a6", 0.92),
        (0.88, 0.16, 0.54, 0.48, "#9dcabf", 1.05),
        (0.76, 0.92, 0.62, 0.54, "#e8bda6", 0.9),
        (0.28, 0.88, 0.52, 0.46, "#96c2c6", 0.9),
        (0.52, 0.46, 0.44, 0.38, "#f2efe9", 0.62),
    ], seed=23, vignette=0.16)
    m = arcset(w, h, int(w * 0.86), int(h * 0.80), 260, 620, (255, 255, 255), alpha=46)
    save(arr, os.path.join(IMG, "bg", "student.jpg"), m, quality=80)

    # 教师端：冷调 —— 长春花蓝 + 灰青
    arr = mesh(w, h, "#e2e3ec", [
        (0.14, 0.12, 0.60, 0.52, "#aeb6dd", 1.1),
        (0.90, 0.26, 0.54, 0.48, "#a9c6ca", 1.05),
        (0.70, 0.92, 0.60, 0.52, "#c9c0dd", 1.0),
        (0.24, 0.84, 0.50, 0.44, "#c7d9dc", 0.85),
        (0.52, 0.44, 0.42, 0.36, "#ebeaf0", 0.6),
    ], seed=37, vignette=0.15)
    m = rings(w, h, int(w * 0.12), int(h * 0.86), 520, 8, (255, 255, 255), alpha=36, width=2)
    save(arr, os.path.join(IMG, "bg", "teacher.jpg"), m, quality=80)

    # 专项工坊：珊瑚 + 紫，略带诊断感
    w2, h2 = 2000, 1300
    arr = mesh(w2, h2, "#ece3e0", [
        (0.10, 0.18, 0.58, 0.52, "#e2ac99", 1.1),
        (0.92, 0.14, 0.52, 0.48, "#b3a6cd", 1.0),
        (0.78, 0.94, 0.58, 0.50, "#c6bcd8", 1.0),
        (0.28, 0.90, 0.48, 0.42, "#ecc9b0", 0.9),
        (0.50, 0.44, 0.40, 0.34, "#f2eae4", 0.6),
    ], seed=51, vignette=0.14)
    save(arr, os.path.join(IMG, "bg", "workshop.jpg"), quality=80)

    # 情景交际：杏 + 苔绿，生活场景感
    arr = mesh(w2, h2, "#ece4d6", [
        (0.12, 0.14, 0.58, 0.50, "#e6bd93", 1.15),
        (0.90, 0.30, 0.52, 0.46, "#a9bb93", 0.95),
        (0.72, 0.92, 0.56, 0.48, "#d8d0b2", 1.0),
        (0.26, 0.88, 0.48, 0.42, "#ecccb2", 0.9),
        (0.50, 0.46, 0.38, 0.32, "#f1ebdf", 0.6),
    ], seed=67, vignette=0.14)
    save(arr, os.path.join(IMG, "bg", "speaking.jpg"), quality=80)

    # 学习测评：蓝 + 紫，冷静
    arr = mesh(w2, h2, "#e4e7ef", [
        (0.10, 0.20, 0.58, 0.52, "#b3c1e2", 1.1),
        (0.90, 0.16, 0.52, 0.48, "#c3cdeb", 0.95),
        (0.76, 0.94, 0.56, 0.48, "#bcb3d6", 0.95),
        (0.24, 0.88, 0.48, 0.42, "#d3dfea", 0.9),
        (0.50, 0.44, 0.40, 0.34, "#eef0f6", 0.65),
    ], seed=83, vignette=0.14)
    save(arr, os.path.join(IMG, "bg", "assessment.jpg"), quality=80)

    # 练习页：低彩度，只留极淡的青灰，避免干扰题目
    arr = mesh(w2, h2, "#eeede8", [
        (0.10, 0.12, 0.58, 0.52, "#dde2d9", 1.05),
        (0.92, 0.22, 0.52, 0.48, "#d6e0e3", 1.0),
        (0.70, 0.94, 0.56, 0.48, "#e6dfcf", 0.9),
        (0.26, 0.86, 0.48, 0.42, "#e2e5dd", 0.85),
    ], seed=97, vignette=0.12)
    save(arr, os.path.join(IMG, "bg", "lesson.jpg"), quality=82)

    # 柔和变体，用于弹窗/抽屉背后的氛围
    arr = mesh(w2, h2, "#f1eee7", [
        (0.20, 0.20, 0.72, 0.62, "#e4d9c6", 1.0),
        (0.84, 0.80, 0.64, 0.56, "#dbe8e9", 1.0),
    ], seed=101, vignette=0.10)
    save(arr, os.path.join(IMG, "bg", "soft.jpg"), quality=80)


def build_covers():
    print("课程封面：")
    specs = [
        ("l1", 11, "#f6f0e4", [(0.16, 0.18, 0.62, 0.58, "#e8cfae", 1.1),
                               (0.88, 0.26, 0.54, 0.50, "#dd8f74", 0.85),
                               (0.70, 0.92, 0.58, 0.52, "#f2d9c6", 0.9),
                               (0.30, 0.86, 0.48, 0.44, "#e9dcc4", 0.85)]),
        ("l2", 23, "#eef5f2", [(0.14, 0.16, 0.60, 0.56, "#8fbdb2", 1.05),
                               (0.90, 0.30, 0.54, 0.50, "#1f5d68", 0.8),
                               (0.72, 0.92, 0.56, 0.50, "#d8e6df", 0.9),
                               (0.26, 0.88, 0.46, 0.42, "#c9a06a", 0.5)]),
        ("l3", 37, "#f2f1f8", [(0.16, 0.20, 0.60, 0.56, "#b3a8d9", 1.05),
                               (0.88, 0.22, 0.54, 0.50, "#6f6fb0", 0.72),
                               (0.70, 0.92, 0.56, 0.50, "#ded9ef", 0.9),
                               (0.28, 0.86, 0.46, 0.42, "#cbb9dd", 0.75)]),
        ("c1", 53, "#f7f5ee", [(0.14, 0.18, 0.60, 0.56, "#cdd8bd", 1.05),
                               (0.90, 0.26, 0.54, 0.50, "#a8bd97", 0.85),
                               (0.72, 0.94, 0.56, 0.50, "#f0ead8", 0.9),
                               (0.26, 0.88, 0.46, 0.42, "#e6dcc0", 0.8)]),
        ("c2", 71, "#f2f5f8", [(0.16, 0.16, 0.60, 0.56, "#9fb3c9", 1.05),
                               (0.88, 0.30, 0.54, 0.50, "#4a6785", 0.75),
                               (0.70, 0.92, 0.56, 0.50, "#e2e9ee", 0.9),
                               (0.26, 0.86, 0.46, 0.42, "#d5dee6", 0.85)]),
    ]
    for name, seed, base, blobs in specs:
        w, h = 860, 560
        arr = mesh(w, h, base, blobs, seed=seed, vignette=0.12, light_boost=0.04)
        m = Image.alpha_composite(
            arcset(w, h, int(w * 0.84), int(h * 0.86), 120, 300, (255, 255, 255), alpha=52, width=2),
            wave(w, h, int(h * 0.72), 22, 3.2, (255, 255, 255), alpha=40, width=2))
        save(arr, os.path.join(IMG, "cover", f"{name}.jpg"), m, quality=84)

    print("情景任务封面：")
    scenes = [
        ("s1", 5, "#eef5f1", [("#8fbfb0", 1.0), ("#d9ece4", 0.9)]),
        ("s2", 11, "#f8f1e6", [("#e7b98c", 1.0), ("#f3ddc2", 0.9)]),
        ("s3", 17, "#eff2f8", [("#a8b6d9", 1.0), ("#dbe2f0", 0.9)]),
        ("s4", 23, "#f6f3e8", [("#c3c093", 0.95), ("#eae4cd", 0.9)]),
        ("s5", 29, "#eef4f4", [("#9dc4c6", 1.0), ("#dceceb", 0.9)]),
        ("s6", 35, "#f5eff4", [("#c6a9c6", 0.95), ("#eadce9", 0.9)]),
    ]
    for name, seed, base, cols in scenes:
        w, h = 680, 440
        blobs = [
            (0.14, 0.18, 0.60, 0.56, cols[0][0], cols[0][1]),
            (0.88, 0.28, 0.54, 0.50, cols[0][0], cols[0][1] * 0.6),
            (0.70, 0.94, 0.56, 0.50, cols[1][0], cols[1][1]),
            (0.26, 0.86, 0.46, 0.42, cols[1][0], cols[1][1] * 0.85),
        ]
        arr = mesh(w, h, base, blobs, seed=seed, vignette=0.10, light_boost=0.06)
        m = rings(w, h, int(w * 0.78), int(h * 0.30), 150, 5, (255, 255, 255), alpha=44, width=2)
        save(arr, os.path.join(IMG, "cover", f"{name}.jpg"), m, quality=84)


BADGES = [
    ("tingyin", "听音入门", "#4fa3a0", "#cfeae6"),
    ("shizi", "识字能手", "#b98a5e", "#f0e2cc"),
    ("jushi", "句式搭手", "#7c86c4", "#e0e3f4"),
    ("kaikou", "开口达人", "#d4775f", "#f8ded4"),
    ("pianwu", "偏误克星", "#8f7fb8", "#e7e0f2"),
    ("danyuan", "单元通关", "#c2a15c", "#f6ecd2"),
]


def build_badges():
    print("徽章：")
    for key, label, c1, c2 in BADGES:
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96" role="img" aria-label="{label}">
  <defs>
    <linearGradient id="g-{key}" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{c2}"/><stop offset="1" stop-color="{c1}"/>
    </linearGradient>
    <linearGradient id="s-{key}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#ffffff" stop-opacity=".95"/><stop offset="1" stop-color="#ffffff" stop-opacity=".25"/>
    </linearGradient>
  </defs>
  <path d="M48 4 84 25v46L48 92 12 71V25z" fill="url(#g-{key})" stroke="url(#s-{key})" stroke-width="2.2"/>
  <path d="M48 14 75 30v36L48 82 21 66V30z" fill="none" stroke="#fff" stroke-opacity=".55" stroke-width="1.2" stroke-dasharray="3 5"/>
  <circle cx="48" cy="48" r="19" fill="#fff" fill-opacity=".9"/>
  <circle cx="48" cy="48" r="19" fill="none" stroke="{c1}" stroke-opacity=".35" stroke-width="1.4"/>
  <path d="M39 44c3-4 6-4 9 0s6 4 9 0" fill="none" stroke="{c1}" stroke-width="2.4" stroke-linecap="round"/>
  <path d="M39 52c3-4 6-4 9 0s6 4 9 0" fill="none" stroke="{c1}" stroke-opacity=".5" stroke-width="2.4" stroke-linecap="round"/>
</svg>
'''
        with open(os.path.join(IMG, "badge", f"{key}.svg"), "w", encoding="utf-8") as f:
            f.write(svg)
        print("  ->", key + ".svg")


def build_grain():
    print("纹理：")
    rng = np.random.default_rng(7)
    s = 160
    n = rng.normal(128, 26, (s, s))
    rgba = np.zeros((s, s, 4), dtype=np.uint8)
    v = np.clip(n, 0, 255).astype(np.uint8)
    rgba[..., 0] = v
    rgba[..., 1] = v
    rgba[..., 2] = v
    rgba[..., 3] = 16
    Image.fromarray(rgba, "RGBA").save(os.path.join(IMG, "grain.png"))
    print("  -> grain.png")


if __name__ == "__main__":
    for d in ("bg", "cover", "badge"):
        os.makedirs(os.path.join(IMG, d), exist_ok=True)
    build_backgrounds()
    build_covers()
    build_badges()
    build_grain()
    print("done")
