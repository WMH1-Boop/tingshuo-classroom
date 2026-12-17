# -*- coding: utf-8 -*-
"""
生成扫码进入用的二维码（含标题与地址说明），并用 OpenCV 反解校验，确保真的能扫。

用法：
  python tools/make_qr.py http://192.168.3.57:8080/  "局域网预览"
"""
import os
import sys

import qrcode
from qrcode.constants import ERROR_CORRECT_H
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "share")


def cn_font(size, bold=False):
    """挑一个系统中文字体，找不到就退回默认字体。"""
    cands = [
        (r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\msyh.ttc"),
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
    ]
    for p in cands:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                continue
    return ImageFont.load_default()


def build(url, caption, out_name):
    qr = qrcode.QRCode(version=None, error_correction=ERROR_CORRECT_H, box_size=16, border=4)
    qr.add_data(url)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="#0f1a26", back_color="white").convert("RGB")
    qw, qh = qr_img.size

    pad_x = 56
    pad_top = 64
    pad_bottom = 40
    card_w = max(qw + pad_x * 2, 760)
    card_h = pad_top + qh + 150 + pad_bottom

    card = Image.new("RGB", (card_w, card_h), "white")
    d = ImageDraw.Draw(card)

    # 顶部品牌色细线
    d.rectangle([0, 0, card_w, 8], fill="#157f76")

    f_title = cn_font(38, bold=True)
    f_url = cn_font(26)
    f_tip = cn_font(21)

    title = "听说课堂 · 扫码进入"
    tw = d.textlength(title, font=f_title)
    d.text(((card_w - tw) / 2, 26), title, font=f_title, fill="#0f1a26")

    qx = (card_w - qw) // 2
    qy = pad_top + 34
    card.paste(qr_img, (qx, qy))

    # 二维码四角标记，视觉上更"可扫"
    m = 26
    for (x0, y0, dx, dy) in [
        (qx - m, qy - m, 1, 1), (qx + qw + m, qy - m, -1, 1),
        (qx - m, qy + qh + m, 1, -1), (qx + qw + m, qy + qh + m, -1, -1),
    ]:
        d.line([(x0, y0), (x0 + 34 * dx, y0)], fill="#157f76", width=4)
        d.line([(x0, y0), (x0, y0 + 34 * dy)], fill="#157f76", width=4)

    url_y = qy + qh + 26
    uw = d.textlength(url, font=f_url)
    d.text(((card_w - uw) / 2, url_y), url, font=f_url, fill="#157f76")

    tip = caption
    tpw = d.textlength(tip, font=f_tip)
    d.text(((card_w - tpw) / 2, url_y + 40), tip, font=f_tip, fill="#6a7a8d")

    path = os.path.join(OUT_DIR, out_name)
    card.save(path, quality=95)

    plain = os.path.join(OUT_DIR, "qr-plain.png")
    qr_img.save(plain)

    # ---- 反解校验：确保真的能扫出来 ----
    # 主用 zxing-cpp（与手机扫码同源的 ZXing 实现，长 URL 也能解），
    # 退回 OpenCV（对高版本二维码偶尔检测不到）。
    ok = False
    data = "(未校验)"
    try:
        import numpy as np
        import zxingcpp

        img = np.array(Image.open(path).convert("L"))
        res = zxingcpp.read_barcodes(img)
        data = res[0].text if res else ""
        ok = (data == url)
    except Exception as e:  # noqa: BLE001
        try:
            import cv2
            import numpy as np

            buf = np.frombuffer(open(path, "rb").read(), dtype=np.uint8)
            img = cv2.imdecode(buf, cv2.IMREAD_GRAYSCALE)
            data, _, _ = cv2.QRCodeDetector().detectAndDecode(img)
            ok = (data == url)
        except Exception as e2:  # noqa: BLE001
            print("  ! 校验异常:", e, "/", e2)

    print("  二维码 ->", out_name, card.size)
    print("  内容 ->", url)
    print("  反解 ->", repr(data), "  校验:", "通过" if ok else "未通过")
    return ok


if __name__ == "__main__":
    os.makedirs(OUT_DIR, exist_ok=True)
    url = sys.argv[1] if len(sys.argv) > 1 else "http://192.168.3.57:8080/"
    caption = sys.argv[2] if len(sys.argv) > 2 else "手机与电脑连接同一个 WiFi 后扫码"
    build(url, caption, "扫码进入.png")
