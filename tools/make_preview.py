# -*- coding: utf-8 -*-
"""把自检截图压成 README 用的预览图，并清理临时产物。"""
import os
import shutil
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, "tools", "shots")
OUT = os.path.join(ROOT, "preview")
os.makedirs(OUT, exist_ok=True)

WANT = [
    ("d-index.png", "01-入口.png", 1400),
    ("m-home.png", "02-手机端首页.png", 620),
    ("d-home.png", "03-学生首页.png", 1400),
    ("d-login.png", "04-学生登录.png", 1400),
    ("d-home-vi.png", "05-越南语界面.png", 1400),
    ("d-courses.png", "06-课文列表.png", 1400),
    ("d-lesson.png", "07-小节练习.png", 1400),
    ("d-dash.png", "08-教师工作台.png", 1400),
    ("d-editor.png", "09-课程编辑.png", 1400),
    ("m-dash.png", "10-手机端教师.png", 620),
]

for src, dst, maxw in WANT:
    p = os.path.join(SHOTS, src)
    if not os.path.exists(p):
        print("skip", src)
        continue
    im = Image.open(p).convert("RGB")
    if im.width > maxw:
        im = im.resize((maxw, round(im.height * maxw / im.width)), Image.LANCZOS)
    out = os.path.join(OUT, dst.replace(".png", ".jpg"))
    im.save(out, quality=84, optimize=True, progressive=True)
    print("preview ->", os.path.basename(out), f"{os.path.getsize(out)//1024}KB")

for junk in ("shots", "_chrome", "_cdp", "_dbg", "_dbg2", "_dbg3", "_dbg4", "_cdpx"):
    d = os.path.join(ROOT, "tools", junk)
    if os.path.isdir(d):
        shutil.rmtree(d, ignore_errors=True)
        print("removed tools/" + junk)

import glob
for f in glob.glob(os.path.join(ROOT, "tools", "_chrome-*")) + glob.glob(os.path.join(ROOT, "tools", "_cdp*")):
    shutil.rmtree(f, ignore_errors=True)

print("done")
