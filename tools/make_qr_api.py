# -*- coding: utf-8 -*-
"""生成扫码进入卡片（不依赖 qrcode 库，改用二维码接口出图 + Pillow 排版）。

用法：
  python tools/make_qr_api.py http://49.233.210.164/ "云端正式地址"
"""
import io
import os
import sys
import urllib.parse
import urllib.request

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "share")
URL = sys.argv[1] if len(sys.argv) > 1 else "http://49.233.210.164/"
NOTE = sys.argv[2] if len(sys.argv) > 2 else ""


def font(size, bold=False):
    cands = [
        r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
    ]
    for c in cands:
        if os.path.exists(c):
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                pass
    return ImageFont.load_default()


def fetch_qr(data, size=900):
    qs = urllib.parse.urlencode({"size": f"{size}x{size}", "margin": 0,
                                 "ecc": "H", "data": data})
    url = "https://api.qrserver.com/v1/create-qr-code/?" + qs
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return Image.open(io.BytesIO(r.read())).convert("RGB")


W, H = 900, 1180
card = Image.new("RGB", (W, H), (255, 255, 255))
d = ImageDraw.Draw(card)

# 顶部渐变色带
for y in range(12):
    c = (24, 122, 112)
    d.line([(0, y), (W, y)], fill=c)

d.text((W // 2, 92), "听说课堂", font=font(62, True), fill=(22, 34, 45), anchor="mm")
d.text((W // 2, 168), "中文听说课堂 · 学生端与教师端", font=font(26), fill=(110, 124, 138), anchor="mm")

# 二维码
qr = fetch_qr(URL, 880).resize((620, 620), Image.LANCZOS)
qx = (W - 620) // 2
card.paste(qr, (qx, 226))
d.rounded_rectangle([qx - 14, 212, qx + 634, 860], radius=22, outline=(232, 236, 240), width=3)

d.text((W // 2, 916), URL, font=font(30, True), fill=(24, 122, 112), anchor="mm")
if NOTE:
    d.text((W // 2, 966), NOTE, font=font(24), fill=(120, 132, 144), anchor="mm")

d.text((W // 2, 1030), "扫码进入 · 手机端已适配", font=font(24), fill=(120, 132, 144), anchor="mm")
d.text((W // 2, 1082), "学生端：学习首页 / 单元听说课堂 / 专项纠偏工坊 / 学习测评", font=font(20), fill=(150, 160, 170), anchor="mm")
d.text((W // 2, 1116), "教师端：工作台 / 课程管理 / 录音批阅 / 数据报表", font=font(20), fill=(150, 160, 170), anchor="mm")

os.makedirs(OUT_DIR, exist_ok=True)
card.save(os.path.join(OUT_DIR, "扫码进入.png"))
qr.save(os.path.join(OUT_DIR, "qr-plain.png"))

print("已生成:")
print("  share/扫码进入.png")
print("  share/qr-plain.png")
print("内容:", URL)
