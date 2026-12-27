#!/usr/bin/env python3
"""儿童游戏钞（美钞雕版风格）生成器：正反两面、整版无缝连拼、长边翻转双面打印。

全部是代码画的原创图案（小猫头像、草莓、音符、四叶草……），不含任何真钞或版权角色图像。
尺寸为真钞的约 74%（3.55 × 1.93 英寸），正反两面都标 PLAY MONEY / NOT LEGAL TENDER。

用法：
  python3 play_money.py out.pdf [--bank "BANK OF PLAY"] [--mix 1:4,5:3,10:2,20:1]
                        [--dx 0] [--dy 0] [--preview DIR] [--gallery DIR] [--calibrate]
  --mix       面额:张数，逗号分隔；每张纸 10 张，不满 10 的空位补 $1。
  --dx/--dy   背面整体平移（毫米），校准打印机正反面偏差：正数 = 背面内容朝右 / 朝上（拿着背面看）。
  --preview   另存每页 PNG 预览（需要 PyMuPDF/fitz）。
  --gallery   出预览网页 DIR/index.html：每个面额单张正反面 + 每张纸正反面（需要 PyMuPDF/fitz）。
  --calibrate 只出一张对位校准纸（正反都是十字线），打出来对着光看偏差。
"""
import argparse
import io
import math
import os
import random
import re
import sys

# Windows 控制台默认不是 UTF-8：输出统一用 UTF-8，打中文不报错
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


def missing(module, what):
    """缺 Python 包时说清缺什么、怎么装，不抛原始报错。"""
    venv = ".venv\\Scripts\\python" if os.name == "nt" else ".venv/bin/python"
    return (
        f"这个 Python（{sys.executable}）里没有 {module}，{what}要用它。先装上：\n"
        f'  "{sys.executable}" -m pip install reportlab pymupdf\n'
        "系统不让直接装（externally-managed-environment）就建个虚拟环境，之后都用里面的 Python 跑：\n"
        f'  "{sys.executable}" -m venv .venv\n'
        f"  {venv} -m pip install reportlab pymupdf\n"
        f"Missing Python package: {module}. Install it with the commands above, then run again."
    )


try:
    from reportlab.lib.colors import HexColor, Color
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import inch, mm
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas
except ModuleNotFoundError as e:
    if (e.name or "").split(".")[0] not in ("reportlab", "PIL"):
        raise
    if {"-h", "--help"} & set(sys.argv[1:]):   # 还没装也看得到用法
        print(__doc__)
        print(missing(e.name, "出 PDF "))
        sys.exit(0)
    sys.exit(missing(e.name, "出 PDF "))

COLS, ROWS = 2, 5
BILL_H = 1.93 * inch            # 真钞 2.61" 的 74%
BILL_W = BILL_H * 1.84          # 3.551"，真钞 6.14" 的 58%
BLEED = 0.14 * inch             # 背面底纹出血
SAFE = 0.085 * inch             # 背面画框内缩，吸收正反错位

LAYOUTS = {
    "2x5": (2, 5, 1.93 * inch * 1.84, 1.93 * inch),   # 每纸 10 张，90×49 mm
    "1x3": (1, 3, 6.10 * inch, 3.38 * inch),          # 每纸 3 张超大钞，155×86 mm（匹配 16:9 满幅彩钞，比真美元和百元人民币更大）
}


def set_layout(name):
    global COLS, ROWS, BILL_W, BILL_H
    if name not in LAYOUTS:
        raise SystemExit(f"不支持的排版 {name}，可选：{sorted(LAYOUTS)}")
    COLS, ROWS, BILL_W, BILL_H = LAYOUTS[name]


_CJK_FONT = None


def cjk_font():
    """第一次用到时注册一个中日韩字体。"""
    global _CJK_FONT
    if _CJK_FONT:
        return _CJK_FONT
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    from reportlab.pdfbase.ttfonts import TTFont
    candidates = [
        ("/System/Library/Fonts/Supplemental/Songti.ttc", 0),
        ("/System/Library/Fonts/STHeiti Medium.ttc", 0),
        ("/System/Library/Fonts/PingFang.ttc", 0),
        ("C:/Windows/Fonts/msyhbd.ttc", 0),
        ("C:/Windows/Fonts/simhei.ttf", None),
        ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 0),
        ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0),
    ]
    for fp, idx in candidates:
        if os.path.exists(fp):
            try:
                kw = {"subfontIndex": idx} if idx is not None else {}
                pdfmetrics.registerFont(TTFont("CatMoneyCJK", fp, **kw))
                _CJK_FONT = "CatMoneyCJK"
                return _CJK_FONT
            except Exception:
                pass
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    _CJK_FONT = "STSong-Light"
    return _CJK_FONT


def has_glyph(font, ch):
    if font == "Times-Bold":
        codec = "cp1252"
    else:
        from reportlab.pdfbase import pdfmetrics
        glyphs = getattr(getattr(pdfmetrics.getFont(font), "face", None), "charToGlyph", None)
        if glyphs is not None:
            return bool(glyphs.get(ord(ch)))
        codec = "gbk"
    try:
        ch.encode(codec)
        return True
    except UnicodeEncodeError:
        return False


def char_fonts(text):
    """每个字用哪个字体，都没有的是 None。纯西文（含带重音的）用美钞雕版风格的 Times-Bold；
    有中文等别的文字时整句用中日韩字体，只有带重音的字母和西文符号仍用 Times-Bold（中日韩字体里它们常是空的）。"""
    latin = [has_glyph("Times-Bold", ch) for ch in text]
    if all(latin):
        return ["Times-Bold"] * len(text)
    cjk = cjk_font()
    return ["Times-Bold" if ok and (ord(ch) > 127 or not has_glyph(cjk, ch)) else cjk if has_glyph(cjk, ch) else None
            for ch, ok in zip(text, latin)]


def clean_bank(name):
    """银行名转大写、空白并成一个空格，去掉字体里没有的字（表情之类，印出来是空的）。返回（名字, 去掉的字）。"""
    text = " ".join("".join(ch if ch.isprintable() or ch.isspace() else "" for ch in name.upper()).split())
    fonts = char_fonts(text)
    dropped = "".join(dict.fromkeys(ch for ch, f in zip(text, fonts) if f is None and not 0xFE00 <= ord(ch) <= 0xFE0F))
    return " ".join("".join(ch for ch, f in zip(text, fonts) if f).split()), dropped


GREEN = HexColor("#24402C")
GREEN_MID = HexColor("#4E6B55")
GREEN_LIGHT = HexColor("#A9BDAA")
GREEN_SEAL = HexColor("#2F7A50")
PAPER = HexColor("#F3EEDB")
INK = HexColor("#1F2A21")
PINK = HexColor("#F2A7BD")
PINK_DEEP = HexColor("#C25A7C")
RED = HexColor("#D2484F")
GOLD = HexColor("#D9A62E")
WHITE = HexColor("#FFFFFF")

# 每个面额一套：主色、纸色、花饰瓣数、边框纹、背面两侧小景、小猫配饰、印章字母
STYLE = {
    1:   dict(word="ONE", accent="#2F5D3A", paper="#F3EEDB", lobes=18, strands=3, period=0.9,
              motifs=("strawberry", "flower"), accessory="bow", seal="A"),
    5:   dict(word="FIVE", accent="#6B4A7E", paper="#F1ECE6", lobes=14, strands=4, period=0.7,
              motifs=("note", "heart"), accessory="flower", seal="B"),
    10:  dict(word="TEN", accent="#A0602A", paper="#F5EBD9", lobes=22, strands=2, period=1.2,
              motifs=("clover", "star"), accessory="star", seal="C"),
    20:  dict(word="TWENTY", accent="#2E7A4C", paper="#EAF0DF", lobes=16, strands=5, period=0.8,
              motifs=("cherry", "flower"), accessory="heart", seal="D"),
    50:  dict(word="FIFTY", accent="#9A4458", paper="#F5E9E6", lobes=12, strands=3, period=0.6,
              motifs=("crown", "note"), accessory="crown", seal="E"),
    100: dict(word="ONE HUNDRED", accent="#8C6A12", paper="#E8EFEF", lobes=24, strands=4, period=1.0,
              motifs=("star", "crown"), accessory="crown_bow", seal="F"),
}
DEFAULT_MIX = "1:4,5:3,10:2,20:1"


# ================================================================= 基础图形
def poly(c, pts, close=True, fill=False, stroke=True):
    p = c.beginPath()
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    if close:
        p.close()
    c.drawPath(p, fill=1 if fill else 0, stroke=1 if stroke else 0)


def rosette(c, cx, cy, rx, ry, lobes, layers, color, lw, phase=0.0, amp=0.10):
    c.saveState()
    c.setStrokeColor(color)
    c.setLineWidth(lw)
    for k in range(layers):
        ph = phase + k * 2 * math.pi / layers / lobes
        a = amp + 0.05 * (k % 2)
        pts = []
        for i in range(540):
            t = 2 * math.pi * i / 540
            r = 1 - a + a * math.cos(lobes * t + ph)
            pts.append((cx + rx * r * math.cos(t), cy + ry * r * math.sin(t)))
        poly(c, pts)
    c.restoreState()


def wave_frame(c, x0, y0, x1, y1, thick, color, lw, period, strands):
    """沿矩形中线走一圈的交织波浪纹。"""
    wdt, hgt = x1 - x0, y1 - y0
    perim = 2 * (wdt + hgt)

    def at(s):
        s %= perim
        if s < wdt:
            return x0 + s, y0, (0, 1)
        s -= wdt
        if s < hgt:
            return x1, y0 + s, (-1, 0)
        s -= hgt
        if s < wdt:
            return x1 - s, y1, (0, -1)
        s -= wdt
        return x0, y1 - s, (1, 0)

    cycles = max(4, round(perim / period))
    n = int(perim / 0.5)
    c.saveState()
    c.setStrokeColor(color)
    c.setLineWidth(lw)
    for k in range(strands):
        ph = 2 * math.pi * k / strands
        pts = []
        for i in range(n):
            s = perim * i / n
            px, py, (nx, ny) = at(s)
            off = thick / 2 * math.sin(2 * math.pi * cycles * s / perim + ph)
            pts.append((px + nx * off, py + ny * off))
        poly(c, pts)
    c.restoreState()


def wavy_fill(c, x0, y0, x1, y1, step, color, lw, freq=9.0, seed=0):
    c.saveState()
    c.setStrokeColor(color)
    c.setLineWidth(lw)
    yy, i = y0 - step, seed
    while yy < y1 + step:
        pts, xx = [], x0
        while xx <= x1 + 1.5:
            pts.append((xx, yy + step * 0.45 * math.sin((xx - x0) / freq + i * 0.6)))
            xx += 1.5
        poly(c, pts, close=False)
        yy += step
        i += 1
    c.restoreState()


def engraved(c, cx, cy, text, font, fs, ink, shadow="#8B9482", hi="#F5F0DC"):
    c.saveState()
    c.setFont(font, fs)
    base = cy - fs * 0.35
    c.setFillColor(HexColor(shadow))
    c.drawCentredString(cx + fs * 0.045, base - fs * 0.045, text)
    c.setFillColor(HexColor(hi))
    c.drawCentredString(cx + fs * 0.018, base - fs * 0.018, text)
    c.setFillColor(ink if not isinstance(ink, str) else HexColor(ink))
    c.drawCentredString(cx, base, text)
    c.restoreState()


def arc_width(c, text, fonts, fs, tracking=0.0):
    return sum(c.stringWidth(ch, f, fs) for ch, f in zip(text, fonts)) + tracking * fs * max(0, len(text) - 1)


def arc_text(c, cx, cy, r, text, fonts, fs, color, tracking=0.0):
    """沿圆弧顶部（圆心在下方）居中排字；fonts 是每个字的字体，tracking 是字距占字号的比例。"""
    c.saveState()
    c.setFillColor(color)
    widths = [c.stringWidth(ch, f, fs) for ch, f in zip(text, fonts)]
    total = arc_width(c, text, fonts, fs, tracking)
    a = math.pi / 2 + (total / r) / 2
    for ch, f, w_ in zip(text, fonts, widths):
        mid = a - (w_ / 2) / r
        c.saveState()
        c.translate(cx + r * math.cos(mid), cy + r * math.sin(mid))
        c.rotate(math.degrees(mid) - 90)
        c.setFont(f, fs)
        c.drawCentredString(0, 0, ch)
        c.restoreState()
        a -= (w_ + tracking * fs) / r
    c.restoreState()


def fit_font(c, text, font, fs, max_w):
    w = c.stringWidth(text, font, fs)
    return fs * min(1.0, max_w / w) if w else fs


# ================================================================= 原创小图案
def heart(c, cx, cy, s, fill, stroke=None, lw=0.4):
    pts = []
    for i in range(100):
        t = 2 * math.pi * i / 100
        hx = 16 * math.sin(t) ** 3
        hy = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + hx * s / 17, cy + hy * s / 17 + s * 0.1))
    c.saveState()
    c.setFillColor(fill)
    if stroke:
        c.setStrokeColor(stroke)
        c.setLineWidth(lw)
    poly(c, pts, fill=True, stroke=bool(stroke))
    c.restoreState()


def star(c, cx, cy, s, fill, stroke=GREEN, rot=90):
    pts = []
    for i in range(10):
        r = s if i % 2 == 0 else s * 0.45
        a = math.radians(rot + 36 * i)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    c.saveState()
    c.setFillColor(fill)
    c.setStrokeColor(stroke)
    c.setLineWidth(0.4)
    poly(c, pts, fill=True)
    c.restoreState()


def flower(c, cx, cy, r, petal=WHITE, center=GOLD, petals=5):
    c.saveState()
    c.setFillColor(petal)
    c.setStrokeColor(GREEN)
    c.setLineWidth(0.35)
    for i in range(petals):
        a = math.radians(90 + 360 * i / petals)
        c.circle(cx + r * 0.55 * math.cos(a), cy + r * 0.55 * math.sin(a), r * 0.45, stroke=1, fill=1)
    c.setFillColor(center)
    c.circle(cx, cy, r * 0.30, stroke=1, fill=1)
    c.restoreState()


def strawberry(c, cx, cy, s):
    c.saveState()
    pts = []
    for i in range(100):
        t = 2 * math.pi * i / 100
        pts.append((cx + math.sin(t) * (0.75 + 0.25 * math.cos(t)) * s, cy + (0.9 * math.cos(t) - 0.15) * s))
    c.setFillColor(RED)
    c.setStrokeColor(HexColor("#7A2328"))
    c.setLineWidth(0.4)
    poly(c, pts, fill=True)
    c.setFillColor(HexColor("#FFE9A8"))
    for gx, gy in [(-0.35, 0.3), (0.0, 0.4), (0.35, 0.3), (-0.45, -0.05), (-0.1, 0.05), (0.25, 0.0),
                   (0.5, -0.1), (-0.25, -0.35), (0.12, -0.4), (0.0, -0.75)]:
        c.ellipse(cx + (gx - 0.045) * s, cy + (gy - 0.07) * s, cx + (gx + 0.045) * s, cy + (gy + 0.07) * s, stroke=0, fill=1)
    c.setFillColor(HexColor("#3E7D47"))
    c.setStrokeColor(GREEN)
    for i in range(5):
        a = math.radians(90 + (i - 2) * 38)
        poly(c, [(cx - s * 0.1, cy + 0.68 * s), (cx + math.cos(a) * s * 0.55, cy + 0.62 * s + math.sin(a) * s * 0.3),
                 (cx + s * 0.1, cy + 0.68 * s)], fill=True)
    c.restoreState()


def note(c, cx, cy, s, fill=INK):
    """双八分音符。"""
    c.saveState()
    c.setFillColor(fill)
    c.setStrokeColor(fill)
    c.setLineWidth(s * 0.09)
    for dx in (-0.4, 0.4):
        c.saveState()
        c.translate(cx + dx * s, cy - 0.55 * s)
        c.rotate(-20)
        c.ellipse(-0.24 * s, -0.17 * s, 0.24 * s, 0.17 * s, stroke=0, fill=1)
        c.restoreState()
        c.line(cx + dx * s + 0.2 * s, cy - 0.5 * s, cx + dx * s + 0.2 * s, cy + 0.55 * s)
    poly(c, [(cx - 0.2 * s, cy + 0.55 * s), (cx + 0.6 * s, cy + 0.7 * s), (cx + 0.6 * s, cy + 0.48 * s),
             (cx - 0.2 * s, cy + 0.33 * s)], fill=True, stroke=False)
    c.restoreState()


def clover(c, cx, cy, s):
    c.saveState()
    c.setStrokeColor(GREEN)
    c.setLineWidth(s * 0.08)
    c.line(cx, cy, cx + 0.25 * s, cy - 0.9 * s)
    for i in range(4):
        a = 45 + 90 * i
        c.saveState()
        c.translate(cx, cy)
        c.rotate(a)
        heart(c, 0, 0.5 * s, 0.5 * s, HexColor("#4C9A5B"), GREEN, 0.35)
        c.restoreState()
    c.restoreState()


def cherry(c, cx, cy, s):
    c.saveState()
    c.setStrokeColor(HexColor("#4B6B34"))
    c.setLineWidth(s * 0.07)
    p = c.beginPath()
    p.moveTo(cx - 0.4 * s, cy - 0.35 * s)
    p.curveTo(cx - 0.3 * s, cy + 0.2 * s, cx, cy + 0.6 * s, cx + 0.15 * s, cy + 0.8 * s)
    p.moveTo(cx + 0.4 * s, cy - 0.45 * s)
    p.curveTo(cx + 0.35 * s, cy + 0.2 * s, cx + 0.2 * s, cy + 0.6 * s, cx + 0.15 * s, cy + 0.8 * s)
    c.drawPath(p, stroke=1, fill=0)
    c.setFillColor(RED)
    c.setStrokeColor(HexColor("#7A2328"))
    c.setLineWidth(0.4)
    c.circle(cx - 0.4 * s, cy - 0.55 * s, 0.3 * s, stroke=1, fill=1)
    c.circle(cx + 0.4 * s, cy - 0.65 * s, 0.3 * s, stroke=1, fill=1)
    c.setFillColor(WHITE)
    c.circle(cx - 0.48 * s, cy - 0.45 * s, 0.07 * s, stroke=0, fill=1)
    c.circle(cx + 0.32 * s, cy - 0.55 * s, 0.07 * s, stroke=0, fill=1)
    c.setFillColor(HexColor("#4C9A5B"))
    c.ellipse(cx + 0.15 * s, cy + 0.6 * s, cx + 0.7 * s, cy + 0.85 * s, stroke=0, fill=1)
    c.restoreState()


def crown(c, cx, cy, s, fill=GOLD):
    pts = [(cx - 0.8 * s, cy - 0.5 * s), (cx - 0.8 * s, cy + 0.35 * s), (cx - 0.4 * s, cy - 0.05 * s),
           (cx, cy + 0.6 * s), (cx + 0.4 * s, cy - 0.05 * s), (cx + 0.8 * s, cy + 0.35 * s), (cx + 0.8 * s, cy - 0.5 * s)]
    c.saveState()
    c.setFillColor(fill)
    c.setStrokeColor(HexColor("#6E5310"))
    c.setLineWidth(0.4)
    poly(c, pts, fill=True)
    c.setFillColor(PINK_DEEP)
    for px, py in ((cx - 0.8 * s, cy + 0.38 * s), (cx, cy + 0.64 * s), (cx + 0.8 * s, cy + 0.38 * s)):
        c.circle(px, py, 0.1 * s, stroke=0, fill=1)
    c.setFillColor(HexColor("#7FB2D9"))
    c.circle(cx, cy - 0.22 * s, 0.14 * s, stroke=0, fill=1)
    c.restoreState()


def bow(c, cx, cy, s, fill):
    c.saveState()
    c.setFillColor(fill)
    c.setStrokeColor(INK)
    c.setLineWidth(0.4)
    poly(c, [(cx, cy), (cx - s, cy + 0.55 * s), (cx - s, cy - 0.55 * s)], fill=True)
    poly(c, [(cx, cy), (cx + s, cy + 0.55 * s), (cx + s, cy - 0.55 * s)], fill=True)
    c.circle(cx, cy, 0.22 * s, stroke=1, fill=1)
    c.restoreState()


MOTIFS = {
    "strawberry": lambda c, x, y, s, a: strawberry(c, x, y - 0.05 * s, s * 0.95),
    "flower": lambda c, x, y, s, a: (flower(c, x - 0.3 * s, y + 0.25 * s, 0.75 * s), heart(c, x + 0.45 * s, y - 0.45 * s, 0.6 * s, PINK, PINK_DEEP)),
    "heart": lambda c, x, y, s, a: (heart(c, x, y, s, PINK, PINK_DEEP), heart(c, x + 0.6 * s, y + 0.55 * s, 0.35 * s, HexColor(a))),
    "note": lambda c, x, y, s, a: note(c, x, y, s * 0.9, HexColor(a)),
    "clover": lambda c, x, y, s, a: clover(c, x, y + 0.1 * s, s),
    "star": lambda c, x, y, s, a: (star(c, x, y, s, GOLD), star(c, x + 0.7 * s, y + 0.6 * s, 0.3 * s, PINK)),
    "cherry": lambda c, x, y, s, a: cherry(c, x, y, s),
    "crown": lambda c, x, y, s, a: crown(c, x, y, s),
}


def kitten(c, cx, cy, s, accent, accessory):
    """原创小猫头像（CatBox 猫）：圆脸、三角耳、腮红，配饰按面额变化。"""
    face = HexColor("#FFF9EE")
    c.saveState()
    c.setStrokeColor(INK)
    c.setLineWidth(s * 0.035)
    # 身体（小斗篷领子）
    c.setFillColor(accent)
    p = c.beginPath()
    p.moveTo(cx - 0.75 * s, cy - 1.25 * s)
    p.curveTo(cx - 0.7 * s, cy - 0.75 * s, cx + 0.7 * s, cy - 0.75 * s, cx + 0.75 * s, cy - 1.25 * s)
    p.close()
    c.drawPath(p, stroke=1, fill=1)
    # 耳朵
    for sx in (-1, 1):
        c.setFillColor(face)
        poly(c, [(cx + sx * 0.78 * s, cy + 0.3 * s), (cx + sx * 0.72 * s, cy + 1.05 * s), (cx + sx * 0.2 * s, cy + 0.72 * s)], fill=True)
        c.setFillColor(PINK)
        c.setLineWidth(0)
        poly(c, [(cx + sx * 0.68 * s, cy + 0.42 * s), (cx + sx * 0.66 * s, cy + 0.88 * s), (cx + sx * 0.33 * s, cy + 0.68 * s)], fill=True, stroke=False)
        c.setLineWidth(s * 0.035)
    # 脸
    c.setFillColor(face)
    c.ellipse(cx - 0.85 * s, cy - 0.78 * s, cx + 0.85 * s, cy + 0.78 * s, stroke=1, fill=1)
    # 眼睛、腮红、鼻子、嘴
    c.setFillColor(INK)
    for sx in (-1, 1):
        c.ellipse(cx + sx * 0.36 * s - 0.08 * s, cy + 0.02 * s, cx + sx * 0.36 * s + 0.08 * s, cy + 0.2 * s, stroke=0, fill=1)
    c.setFillColor(WHITE)
    for sx in (-1, 1):
        c.circle(cx + sx * 0.36 * s + 0.025 * s, cy + 0.15 * s, 0.03 * s, stroke=0, fill=1)
    c.setFillColor(HexColor("#F7C6D3"))
    for sx in (-1, 1):
        c.ellipse(cx + sx * 0.55 * s - 0.13 * s, cy - 0.22 * s, cx + sx * 0.55 * s + 0.13 * s, cy - 0.1 * s, stroke=0, fill=1)
    c.setFillColor(PINK_DEEP)
    poly(c, [(cx - 0.07 * s, cy - 0.08 * s), (cx + 0.07 * s, cy - 0.08 * s), (cx, cy - 0.17 * s)], fill=True, stroke=False)
    c.setLineWidth(s * 0.03)
    p = c.beginPath()
    p.moveTo(cx - 0.16 * s, cy - 0.24 * s)
    p.curveTo(cx - 0.1 * s, cy - 0.32 * s, cx, cy - 0.3 * s, cx, cy - 0.17 * s)
    p.curveTo(cx, cy - 0.3 * s, cx + 0.1 * s, cy - 0.32 * s, cx + 0.16 * s, cy - 0.24 * s)
    c.drawPath(p, stroke=1, fill=0)
    # 胡须
    c.setLineWidth(s * 0.02)
    for sx in (-1, 1):
        for dy in (-0.06, -0.16):
            c.line(cx + sx * 0.62 * s, cy + dy * s, cx + sx * 1.0 * s, cy + (dy + 0.04 * (1 if dy > -0.1 else -1)) * s)
    # 配饰
    if accessory in ("bow", "crown_bow"):
        bow(c, cx + 0.5 * s, cy + 0.72 * s, 0.26 * s, accent if accessory == "bow" else PINK)
    if accessory == "flower":
        for i, dx in enumerate((-0.45, -0.1, 0.25)):
            flower(c, cx + dx * s, cy + (0.74 + 0.04 * (i == 1)) * s, 0.17 * s, WHITE if i != 1 else PINK, GOLD)
    if accessory == "star":
        star(c, cx + 0.5 * s, cy + 0.6 * s, 0.2 * s, GOLD)
    if accessory == "heart":
        heart(c, cx + 0.5 * s, cy + 0.62 * s, 0.2 * s, PINK, PINK_DEEP)
    if accessory in ("crown", "crown_bow"):
        crown(c, cx - 0.05 * s, cy + 0.95 * s, 0.33 * s)
    c.restoreState()


# ================================================================= 正面
def draw_front(c, x, y, w, h, d, bank, serial):
    st = STYLE[d]
    acc = HexColor(st["accent"])
    val = str(d)
    c.saveState()
    p = c.beginPath()
    p.rect(x, y, w, h)
    c.clipPath(p, stroke=0, fill=0)
    c.setFillColor(HexColor(st["paper"]))
    c.rect(x, y, w, h, stroke=0, fill=1)
    wavy_fill(c, x, y, x + w, y + h, 3.2, Color(0.55, 0.65, 0.55, 0.18), 0.3, seed=d)

    # 外框：深绿边 + 波浪纹
    m = h * 0.035
    bw = h * 0.075
    c.setStrokeColor(GREEN)
    c.setLineWidth(bw)
    c.rect(x + m + bw / 2, y + m + bw / 2, w - 2 * m - bw, h - 2 * m - bw, stroke=1, fill=0)
    wave_frame(c, x + m + bw / 2, y + m + bw / 2, x + w - m - bw / 2, y + h - m - bw / 2, bw * 0.75,
               HexColor("#C9D6C5"), 0.3, h * st["period"] * 0.08, st["strands"])
    c.setLineWidth(0.5)
    c.rect(x + m + bw + 1.2, y + m + bw + 1.2, w - 2 * (m + bw + 1.2), h - 2 * (m + bw + 1.2), stroke=1, fill=0)
    ix0, iy0, ix1, iy1 = x + m + bw, y + m + bw, x + w - m - bw, y + h - m - bw
    iw, ih = ix1 - ix0, iy1 - iy0
    mx = (ix0 + ix1) / 2

    # 中央椭圆头像
    py_ = iy0 + ih * 0.44
    orx, ory = ih * 0.235, ih * 0.30
    rosette(c, mx, py_, orx * 1.22, ory * 1.13, st["lobes"] * 2, 3, GREEN_LIGHT, 0.3)
    c.setFillColor(GREEN)
    c.ellipse(mx - orx * 1.08, py_ - ory * 1.06, mx + orx * 1.08, py_ + ory * 1.06, stroke=0, fill=1)
    c.setFillColor(HexColor("#DCE3D3"))
    c.ellipse(mx - orx, py_ - ory, mx + orx, py_ + ory, stroke=0, fill=1)
    c.saveState()
    pp = c.beginPath()
    pp.ellipse(mx - orx, py_ - ory, 2 * orx, 2 * ory)
    c.clipPath(pp, stroke=0, fill=0)
    c.setStrokeColor(Color(0.3, 0.42, 0.33, 0.45))
    c.setLineWidth(0.25)
    for k in range(-40, 41):
        c.line(mx + k * 1.6 - ory, py_ - ory, mx + k * 1.6 + ory, py_ + ory)
    kitten(c, mx, py_ - ory * 0.05, orx * 0.62, acc, st["accessory"])
    c.restoreState()
    c.setStrokeColor(HexColor("#E9EFE2"))
    c.setLineWidth(0.6)
    c.ellipse(mx - orx * 1.04, py_ - ory * 1.03, mx + orx * 1.04, py_ + ory * 1.03, stroke=1, fill=0)

    # 顶部弧形横幅 + 行名
    R = ih * 2.6
    ccy = iy1 - ih * 0.12 - R
    c.setFillColor(HexColor("#F7F2E0"))
    c.setStrokeColor(GREEN)
    c.setLineWidth(0.7)
    half = math.asin(min(0.99, iw * 0.30 / R))
    outer, inner = R + ih * 0.075, R - ih * 0.075
    pts = [(mx + outer * math.sin(t), ccy + outer * math.cos(t)) for t in [(-half + 2 * half * i / 60) for i in range(61)]]
    pts += [(mx + inner * math.sin(t), ccy + inner * math.cos(t)) for t in [(half - 2 * half * i / 60) for i in range(61)]]
    poly(c, pts, fill=True)
    bf = char_fonts(bank)
    fs = ih * 0.11
    while arc_width(c, bank, bf, fs, 0.05) > 2 * half * R * 0.92:
        fs *= 0.95
    arc_text(c, mx + 0.5, ccy - fs * 0.33 - 0.5, R, bank, bf, fs, HexColor("#9FAE9C"), tracking=0.05)
    arc_text(c, mx, ccy - fs * 0.33, R, bank, bf, fs, GREEN, tracking=0.05)

    # 底部面额飘带
    word = f"{st['word']} PLAY DOLLAR{'S' if d > 1 else ''}"
    rw, rh = iw * 0.42, ih * 0.11
    c.setFillColor(HexColor("#F7F2E0"))
    c.setStrokeColor(GREEN)
    c.setLineWidth(0.6)
    c.roundRect(mx - rw / 2, iy0 + ih * 0.015, rw, rh, rh * 0.3, stroke=1, fill=1)
    fs = fit_font(c, word, "Times-Bold", rh * 0.72, rw * 0.92)
    c.setFillColor(GREEN)
    c.setFont("Times-Bold", fs)
    c.drawCentredString(mx, iy0 + ih * 0.015 + rh * 0.27, word)

    # 左印章（字母）与右印章（爱心）
    lx, sy_ = ix0 + iw * 0.25, iy0 + ih * 0.45
    sr = ih * 0.13
    rosette(c, lx, sy_, sr, sr, 28, 2, INK, 0.45, amp=0.08)
    c.setFillColor(PAPER)
    c.circle(lx, sy_, sr * 0.7, stroke=0, fill=1)
    c.setStrokeColor(INK)
    c.setLineWidth(0.5)
    c.circle(lx, sy_, sr * 0.7, stroke=1, fill=0)
    engraved(c, lx, sy_, st["seal"], "Times-Bold", sr * 0.95, INK)
    rx_ = ix1 - iw * 0.25
    rosette(c, rx_, sy_ - ih * 0.04, sr, sr, 32, 2, GREEN_SEAL, 0.45, amp=0.08)
    c.setFillColor(HexColor("#E6F0E4"))
    c.circle(rx_, sy_ - ih * 0.04, sr * 0.7, stroke=0, fill=1)
    heart(c, rx_, sy_ - ih * 0.05, sr * 0.45, GREEN_SEAL)

    # 编号
    c.setFillColor(GREEN_SEAL)
    c.setFont("Courier-Bold", ih * 0.062)
    c.drawCentredString(ix1 - iw * 0.235, iy0 + ih * 0.645, serial)
    c.drawCentredString(ix0 + iw * 0.25, iy0 + ih * 0.215, serial)
    c.setFillColor(GREEN_MID)
    c.setFont("Helvetica-Bold", ih * 0.042)
    c.drawCentredString(ix1 - iw * 0.255, iy0 + ih * 0.245, "PLAY MONEY")
    c.setFont("Helvetica", ih * 0.036)
    c.drawCentredString(ix1 - iw * 0.255, iy0 + ih * 0.195, "NOT LEGAL TENDER")

    # 四角面额
    cfs = {1: 0.20, 2: 0.15, 3: 0.11}[len(val)] * ih
    for (cx_, cy_, ink) in ((ix0 + iw * 0.075, iy1 - ih * 0.14, INK), (ix1 - iw * 0.075, iy1 - ih * 0.14, INK),
                            (ix0 + iw * 0.075, iy0 + ih * 0.14, INK), (ix1 - iw * 0.085, iy0 + ih * 0.15, acc)):
        rosette(c, cx_, cy_, cfs * 0.75, cfs * 0.75, 10, 2, GREEN_LIGHT, 0.3)
        engraved(c, cx_, cy_, val, "Times-Bold", cfs, ink)
    c.restoreState()


# ================================================================= 背面
def draw_back(c, x, y, w, h, d, bank):
    st = STYLE[d]
    acc = HexColor(st["accent"])
    val = str(d)
    fx0, fy0, fx1, fy1 = x + SAFE, y + SAFE, x + w - SAFE, y + h - SAFE
    fw, fh = fx1 - fx0, fy1 - fy0
    bw = fh * 0.085
    c.saveState()
    c.setFillColor(GREEN)
    c.roundRect(fx0, fy0, fw, fh, fh * 0.05, stroke=0, fill=1)
    wave_frame(c, fx0 + bw / 2, fy0 + bw / 2, fx1 - bw / 2, fy1 - bw / 2, bw * 0.62, HexColor("#BFD0BE"), 0.3,
               h * st["period"] * 0.08, st["strands"])
    c.setFillColor(HexColor(st["paper"]))
    c.roundRect(fx0 + bw, fy0 + bw, fw - 2 * bw, fh - 2 * bw, fh * 0.035, stroke=0, fill=1)
    c.restoreState()
    ix0, iy0, ix1, iy1 = fx0 + bw, fy0 + bw, fx1 - bw, fy1 - bw
    iw, ih = ix1 - ix0, iy1 - iy0
    mx, my = (ix0 + ix1) / 2, (iy0 + iy1) / 2
    c.saveState()
    p = c.beginPath()
    p.roundRect(ix0, iy0, iw, ih, fh * 0.035)
    c.clipPath(p, stroke=0, fill=0)
    wavy_fill(c, ix0, iy0, ix1, iy1, 3.0, Color(0.55, 0.65, 0.55, 0.16), 0.3, freq=6 + d % 7, seed=d)
    c.restoreState()

    # 中央花饰 + 大面额
    cy_ = my - ih * 0.03
    rosette(c, mx, cy_, ih * 0.37, ih * 0.35, st["lobes"], 6, GREEN_LIGHT, 0.3)
    rosette(c, mx, cy_, ih * 0.29, ih * 0.28, st["lobes"] // 2 + 3, 4, acc, 0.35, phase=0.4)
    c.saveState()
    c.setFillColor(HexColor(st["paper"]))
    c.circle(mx, cy_, ih * 0.215, stroke=0, fill=1)
    c.setStrokeColor(GREEN)
    c.setLineWidth(0.8)
    c.circle(mx, cy_, ih * 0.215, stroke=1, fill=0)
    c.setLineWidth(0.3)
    c.circle(mx, cy_, ih * 0.195, stroke=1, fill=0)
    c.restoreState()
    nfs = {1: 0.30, 2: 0.24, 3: 0.17}[len(val)] * ih
    engraved(c, mx, cy_, val, "Times-Bold", nfs, acc)

    # 顶部弧形行名、底部格言与面额
    bf = char_fonts(bank)
    fs = ih * 0.115
    while arc_width(c, bank, bf, fs) > iw * 0.62:
        fs *= 0.95
    arc_text(c, mx, my - ih * 1.15, ih * 1.52, bank, bf, fs, GREEN)
    c.setFillColor(GREEN_MID)
    c.setFont("Times-Italic", ih * 0.072)
    c.drawCentredString(mx, iy0 + ih * 0.13, "In Friendship We Trust")
    word = f"{st['word']} PLAY DOLLAR{'S' if d > 1 else ''}"
    c.setFillColor(acc)
    fs2 = fit_font(c, word, "Times-Bold", ih * 0.085, iw * 0.5)
    c.setFont("Times-Bold", fs2)
    c.drawCentredString(mx, iy0 + ih * 0.03, word)
    c.setFillColor(GREEN_MID)
    c.setFont("Helvetica", ih * 0.045)
    c.drawCentredString(mx, iy1 - ih * 0.245, "PLAY MONEY • NOT LEGAL TENDER")

    # 两侧小景（按面额换图案）
    vy = my - ih * 0.02
    for vx, motif in zip((ix0 + iw * 0.19, ix1 - iw * 0.19), st["motifs"]):
        rosette(c, vx, vy, ih * 0.21, ih * 0.21, st["lobes"] // 2 + 2, 3, GREEN_LIGHT, 0.25)
        c.setFillColor(PAPER)
        c.circle(vx, vy, ih * 0.155, stroke=0, fill=1)
        c.setStrokeColor(acc)
        c.setLineWidth(0.6)
        c.circle(vx, vy, ih * 0.155, stroke=1, fill=0)
        MOTIFS[motif](c, vx, vy, ih * 0.105, st["accent"])

    # 四角面额（爱心底）
    cfs = {1: 0.16, 2: 0.12, 3: 0.09}[len(val)] * ih
    for (cx_, cy2) in ((ix0 + iw * 0.06, iy1 - ih * 0.11), (ix1 - iw * 0.06, iy1 - ih * 0.11),
                       (ix0 + iw * 0.06, iy0 + ih * 0.11), (ix1 - iw * 0.06, iy0 + ih * 0.11)):
        heart(c, cx_, cy2 - cfs * 0.05, cfs * 0.9, HexColor("#F7D3DE"))
        engraved(c, cx_, cy2, val, "Times-Bold", cfs, INK)


# ================================================================= 排版
MAX_SHEETS = 50                 # 一次最多几张纸：防手滑多打几个 0，出几个 GB 的 PDF


def half_width(s):
    """中文输入法打的全角标点当半角。"""
    return s.translate(str.maketrans("：，；", ":,;"))


def too_many():
    raise SystemExit(f"张数太多：一次最多 {MAX_SHEETS} 张纸（{MAX_SHEETS * COLS * ROWS} 张钞票），分几次出")


def parse_mix(s):
    out = []
    for part in half_width(s).split(","):
        part = part.strip()
        if not part:
            continue
        dv, _, n = part.partition(":")
        try:
            dv, count = int(dv.strip().lstrip("$")), int(n.strip() or 1)
        except ValueError:
            raise SystemExit(f"看不懂「{part}」：写成 面额:张数，逗号分隔，如 1:4,5:3，都用整数") from None
        if dv not in STYLE:
            raise SystemExit(f"不支持的面额 {dv}，可选：{sorted(STYLE)}")
        if count <= 0:
            raise SystemExit(f"面额 {dv} 的张数必须大于 0：{count}")
        if len(out) + count > MAX_SHEETS * COLS * ROWS:
            too_many()
        out += [dv] * count
    if not out:
        raise SystemExit("至少需要 1 张钞票")
    per = COLS * ROWS
    pad = (-len(out)) % per
    out += [1] * pad
    return sorted(out), pad


def parse_sheets(spec):
    """分号分隔的多版组合（每版 10 张，各版独立排序，不跨版打散）。"""
    chunks, total_pad = [], 0
    for seg in half_width(spec).split(";"):
        seg = seg.strip()
        if not seg:
            continue
        bills, pad = parse_mix(seg)
        per = COLS * ROWS
        for i in range(0, len(bills), per):
            chunks.append(bills[i:i + per])
        total_pad += pad
        if len(chunks) > MAX_SHEETS:
            too_many()
    if not chunks:
        raise SystemExit("至少需要 1 张钞票")
    return chunks, total_pad


def grid():
    pw, ph = letter
    tw, th = COLS * BILL_W, ROWS * BILL_H
    return (pw - tw) / 2, (ph - th) / 2, tw, th


def cut_lines(c, sx, sy, tw, th):
    """极淡细裁切线：从纸边（留 8pt 可打印边距）一直延到钞票外边缘并略微伸进底纸 3.5pt 形成小十字，中线交点亦加微小十字（均不碰花框）。"""
    pw, ph = letter
    c.saveState()
    c.setStrokeColor(HexColor("#B5BCB3"))
    c.setLineWidth(0.35)
    edge, inward = 8, 3.5
    for k in range(COLS + 1):
        vx = sx + k * BILL_W
        c.line(vx, edge, vx, sy + inward)
        c.line(vx, sy + th - inward, vx, ph - edge)
    for k in range(ROWS + 1):
        hy = sy + k * BILL_H
        c.line(edge, hy, sx + inward, hy)
        c.line(sx + tw - inward, hy, pw - edge, hy)
    # 中线与横切线交点的微小十字（切开中线后左右两条都保留横切对位点）
    for k in range(1, COLS):
        vx = sx + k * BILL_W
        for r in range(1, ROWS):
            hy = sy + r * BILL_H
            c.line(vx - inward, hy, vx + inward, hy)
            c.line(vx, hy - inward, vx, hy + inward)
    c.restoreState()


def calibrate(c, dx, dy):
    """校准纸：正面在格线交点画十字；背面在镜像位置画同样的十字（实线圈）。对光看两个十字的偏差。"""
    sx, sy, tw, th = grid()
    pw, _ = letter
    pts = [(sx + i * BILL_W, sy + j * BILL_H) for i in range(COLS + 1) for j in range(ROWS + 1)]
    c.setStrokeColor(INK)
    c.setLineWidth(0.4)
    for px, py in pts:
        c.line(px - 14, py, px + 14, py)
        c.line(px, py - 14, px, py + 14)
    c.setFont("Helvetica", 9)
    c.drawCentredString(pw / 2, sy - 30, "FRONT - hold to light, compare with back crosses")
    c.showPage()
    c.translate(dx * mm, dy * mm)
    c.setStrokeColor(RED)
    c.setLineWidth(0.4)
    for px, py in pts:
        bx = pw - px
        c.circle(bx, py, 6, stroke=1, fill=0)
        c.line(bx - 14, py, bx + 14, py)
        c.line(bx, py - 14, bx, py + 14)
        for k in range(1, 4):           # 1 mm 刻度
            c.line(bx + k * mm, py - 2, bx + k * mm, py + 2)
            c.line(bx - k * mm, py - 2, bx - k * mm, py + 2)
            c.line(bx - 2, py + k * mm, bx + 2, py + k * mm)
            c.line(bx - 2, py - k * mm, bx + 2, py - k * mm)
    c.setFont("Helvetica", 9)
    c.drawCentredString(pw / 2, sy - 30, f"BACK  dx={dx}mm dy={dy}mm")
    c.showPage()


# ================================================================= 外部底图（AI 生图 / 雕版图）
ART_EXTS = (".png", ".jpg", ".jpeg", ".webp")


def find_art(art_dir, side, d):
    if not art_dir:
        return None
    for ext in ART_EXTS:
        p = os.path.join(art_dir, f"{side}_{d}{ext}")
        if os.path.isfile(p):
            return p
    return None


def prep_art(path, cache):
    """裁掉不均匀外白边并采样底纸颜色，返回 (ImageReader, w, h, Color)。"""
    if path in cache:
        return cache[path]
    from PIL import Image
    try:
        with Image.open(path) as raw_im:
            im = raw_im.convert("RGB")
    except (OSError, ValueError):
        sys.exit(f"底图打不开（不是图片或已损坏）：{path}")
    w, h = im.size
    px = im.load()
    ix, iy = min(4, max(0, w - 1)), min(4, max(0, h - 1))
    corners = [px[ix, iy], px[w - 1 - ix, iy], px[ix, h - 1 - iy], px[w - 1 - ix, h - 1 - iy]]
    bg = tuple(sorted(c[i] for c in corners)[1] for i in range(3))
    x0, y0, x1, y1 = w, h, 0, 0
    for yy in range(0, h, 2):
        for xx in range(0, w, 2):
            r, g, b = px[xx, yy]
            if abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2]) > 38:
                if xx < x0:
                    x0 = xx
                if xx > x1:
                    x1 = xx
                if yy < y0:
                    y0 = yy
                if yy > y1:
                    y1 = yy
    if x1 > x0 and y1 > y0:
        pad = 2
        im = im.crop((max(0, x0 - pad), max(0, y0 - pad), min(w, x1 + pad + 1), min(h, y1 + pad + 1)))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=95, subsampling=0)
    buf.seek(0)
    res = (ImageReader(buf), im.width, im.height, Color(bg[0] / 255.0, bg[1] / 255.0, bg[2] / 255.0))
    cache[path] = res
    return res


def draw_art(c, x, y, w, h, path, margin_x, margin_y, cache):
    reader, iw, ih, bg = prep_art(path, cache)
    c.saveState()
    p = c.beginPath()
    p.rect(x, y, w, h)
    c.clipPath(p, stroke=0, fill=0)
    c.setFillColor(bg)
    c.rect(x, y, w, h, stroke=0, fill=1)
    aw, ah = w - 2 * margin_x, h - 2 * margin_y
    scale = min(aw / iw, ah / ih)
    dw, dh = iw * scale, ih * scale
    c.drawImage(reader, x + (w - dw) / 2, y + (h - dh) / 2, width=dw, height=dh)
    c.restoreState()


def back_paper_color(art_dir, chunk, cache, side="back"):
    """若背面用了外部底图，取第一张的底纸颜色铺满整版出血区，无缝衔接。"""
    for d in chunk:
        p = find_art(art_dir, side, d)
        if p:
            return prep_art(p, cache)[3]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--bank", default="BANK OF PLAY")
    ap.add_argument("--mix", default=DEFAULT_MIX)
    ap.add_argument("--sheets", default=None, help="分号分隔的多版组合，每版一张纸")
    ap.add_argument("--layout", default="2x5", choices=sorted(LAYOUTS), help="排版规格：2x5（10张小钞）或 1x3（3张超大钞）")
    ap.add_argument("--serial", default=None)
    ap.add_argument("--art-dir", default=None)
    ap.add_argument("--same-both-sides", action="store_true", help="正反两面都印正面图案")
    ap.add_argument("--unit", default="$", help="预览页里的面额符号或单位（如 $ 或 COINS）")
    ap.add_argument("--set", dest="set_id", default=None, help="多套预览里的套系编号（如 ocean / forest）；传了就并存切换")
    ap.add_argument("--set-name", default=None, help="多套预览里显示的中文/英文套系名")
    ap.add_argument("--dx", type=float, default=0.0)
    ap.add_argument("--dy", type=float, default=0.0)
    ap.add_argument("--preview", default=None)
    ap.add_argument("--gallery", default=None)
    ap.add_argument("--calibrate", action="store_true")
    a = ap.parse_args()

    set_layout(a.layout)
    # 参数和依赖先都查过再动笔，不留半截的文件
    if a.preview or (a.gallery and not a.calibrate):
        try:
            import fitz  # noqa: F401  PyMuPDF
        except ModuleNotFoundError:
            sys.exit(missing("pymupdf", "出预览图"))
    if a.set_id and (".." in a.set_id or not re.fullmatch(r"[A-Za-z0-9._-]+", a.set_id) or a.set_id == "."):
        sys.exit(f"套系编号「{a.set_id}」不行：只能用英文字母、数字、点、短横和下划线")
    if os.path.isdir(a.out):
        sys.exit(f"输出要写一个文件名，「{a.out}」是个文件夹（比如 {os.path.join(a.out, 'money.pdf')}）")
    for folder in (a.preview, a.gallery):
        if folder and os.path.exists(folder) and not os.path.isdir(folder):
            sys.exit(f"「{folder}」是个文件，--preview / --gallery 要给文件夹")
    if a.art_dir:
        if not os.path.isdir(a.art_dir):
            sys.exit(f"找不到底图文件夹：{a.art_dir}")
        if not any(find_art(a.art_dir, side, d) for side in ("front", "back") for d in STYLE):
            print(f"底图文件夹里没有 front_<面额> / back_<面额> 的图片，用内置图案：{a.art_dir}")
    if not (abs(a.dx) <= 20 and abs(a.dy) <= 20):
        sys.exit("--dx / --dy 单位是毫米，只用来校正打印机的正反偏差，范围 -20 到 20")
    bank, dropped = clean_bank(a.bank)
    if dropped:
        print(f"银行名里这些字印不出来，去掉了：{dropped}")
    if a.bank.strip() and not bank:
        sys.exit("银行名里没有能印的字，换个名字")
    if not a.calibrate:
        if a.sheets:
            chunks, pad = parse_sheets(a.sheets)
            bills = [d for ch in chunks for d in ch]
        else:
            bills, pad = parse_mix(a.mix)
            per = COLS * ROWS
            chunks = [bills[i:i + per] for i in range(0, len(bills), per)]

    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    c = canvas.Canvas(a.out, pagesize=letter)
    c.setTitle(f"{a.bank} - play money (duplex, long edge)")
    pw, _ = letter
    art_cache = {}
    back_side = "front" if a.same_both_sides else "back"
    if a.calibrate:
        calibrate(c, a.dx, a.dy)
        sheets = 1
    else:
        rnd = random.Random(a.serial or a.sheets or a.mix)
        sx, sy, tw, th = grid()
        sheets = len(chunks)
        for at, chunk in enumerate(chunks, 1):
            if sheets > 3:
                print(f"正在画第 {at}/{sheets} 张纸", flush=True)
            serials = []
            for i, d in enumerate(chunk):
                col, row = i % COLS, ROWS - 1 - i // COLS
                bx, by = sx + col * BILL_W, sy + row * BILL_H
                serial = a.serial or f"PM {rnd.randint(10000000, 99999999)} {chr(65 + rnd.randint(0, 25))}"
                serials.append(serial)
                fp = find_art(a.art_dir, "front", d)
                if fp:
                    draw_art(c, bx, by, BILL_W, BILL_H, fp, 6.5, 6.5, art_cache)
                else:
                    draw_front(c, bx, by, BILL_W, BILL_H, d, bank, serial)
            cut_lines(c, sx, sy, tw, th)
            c.showPage()
            # 背面：长边翻转 → 左右镜像排位；底纹出血 + 画框内缩，错位 2 mm 内看不出
            c.saveState()
            c.translate(a.dx * mm, a.dy * mm)
            bcol = back_paper_color(a.art_dir, chunk, art_cache, side=back_side)
            if bcol is not None:
                c.setFillColor(bcol)
                c.rect(sx - BLEED, sy - BLEED, tw + 2 * BLEED, th + 2 * BLEED, stroke=0, fill=1)
            else:
                c.setFillColor(PAPER)
                c.rect(sx - BLEED, sy - BLEED, tw + 2 * BLEED, th + 2 * BLEED, stroke=0, fill=1)
                wavy_fill(c, sx - BLEED, sy - BLEED, sx + tw + BLEED, sy + th + BLEED, 4.0, HexColor("#D9E2D0"), 0.35)
            for i, d in enumerate(chunk):
                col, row = i % COLS, ROWS - 1 - i // COLS
                bx, by = pw - sx - (col + 1) * BILL_W, sy + row * BILL_H
                bp = find_art(a.art_dir, back_side, d)
                if bp:
                    # 每张钞票靠外边缘的出血区用它自己的底纸色铺满，多色套系也不串色
                    _, _, _, bgc = prep_art(bp, art_cache)
                    c.saveState()
                    c.setFillColor(bgc)
                    ex0 = bx - (BLEED if col == COLS - 1 else 0)
                    ex1 = bx + BILL_W + (BLEED if col == 0 else 0)
                    ey0 = by - (BLEED if row == 0 else 0)
                    ey1 = by + BILL_H + (BLEED if row == ROWS - 1 else 0)
                    c.rect(ex0, ey0, ex1 - ex0, ey1 - ey0, stroke=0, fill=1)
                    c.restoreState()
                    draw_art(c, bx, by, BILL_W, BILL_H, bp, 6.5, 6.5, art_cache)
                elif a.same_both_sides:
                    draw_front(c, bx, by, BILL_W, BILL_H, d, bank, serials[i])
                else:
                    draw_back(c, bx, by, BILL_W, BILL_H, d, bank)
            c.restoreState()
            c.showPage()
        counts = {d: bills.count(d) for d in sorted(set(bills))}
        print("bills:", ", ".join(f"${d}×{n}" for d, n in counts.items()), f"(补了 {pad} 张 $1)" if pad else "")
    c.save()
    print("sheets:", sheets, "pdf:", a.out)

    if a.preview:
        import fitz  # PyMuPDF
        os.makedirs(a.preview, exist_ok=True)
        doc = fitz.open(a.out)
        for i, page in enumerate(doc):
            pth = os.path.join(a.preview, f"page{i + 1}.png")
            page.get_pixmap(dpi=110).save(pth)
            print("preview:", pth)

    if a.gallery and not a.calibrate:
        gallery(a.gallery, a.out, bank, bills, chunks, a.serial, a.art_dir, art_cache, a.dx, a.dy, a.same_both_sides,
                unit=a.unit, set_id=a.set_id, set_name=a.set_name or a.bank, layout=a.layout)


def fmt_val(d, unit):
    return f"{unit}{d}" if unit in ("$", "€", "¥", "£") else f"{d} {unit}"


def load_sets(out_dir):
    """读已有的套系清单；没有当空的，坏了就停下，不拿新的盖掉。"""
    import json
    file = os.path.join(out_dir, "sets.json")
    if not os.path.isfile(file):
        return []
    try:
        with open(file, encoding="utf-8") as f:
            sets = json.load(f)
        if isinstance(sets, list) and all(isinstance(s, dict) for s in sets):
            return sets
    except ValueError:
        pass
    raise SystemExit(f"{file} 的内容坏了，先修好再用；原文件没有动")


def gallery(out_dir, pdf, bank, bills, chunks, serial, art_dir=None, art_cache=None, dx=0.0, dy=0.0,
            same_both_sides=False, unit="$", set_id=None, set_name=None, layout="2x5"):
    """预览网页 out_dir/index.html：支持单套或多套并存切换，每个面额单张正反面 + 每版打印图与独立双面 PDF。"""
    import html
    import json
    import tempfile
    from datetime import datetime

    import fitz  # PyMuPDF

    if art_cache is None:
        art_cache = {}
    if set_id and (set_id in (".", "..") or ".." in set_id or not re.fullmatch(r"[A-Za-z0-9._-]+", set_id)):
        raise ValueError(f"invalid set_id: {set_id!r}")
    sets_list = load_sets(out_dir) if set_id else []
    back_side = "front" if same_both_sides else "back"
    prefix = f"sets/{set_id}/" if set_id else ""
    base = os.path.join(out_dir, "sets", set_id) if set_id else out_dir
    img = os.path.join(base, "img")
    pdf_dir = os.path.join(base, "pdf")
    os.makedirs(img, exist_ok=True)
    os.makedirs(pdf_dir, exist_ok=True)
    notes = sorted(STYLE)
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = os.path.join(tmpdir, "single.pdf")
        c = canvas.Canvas(tmp, pagesize=(BILL_W, BILL_H))
        for d in notes:
            fp = find_art(art_dir, "front", d)
            if fp:
                draw_art(c, 0, 0, BILL_W, BILL_H, fp, 6.5, 6.5, art_cache)
            else:
                draw_front(c, 0, 0, BILL_W, BILL_H, d, bank, serial or "PM 12345678 A")
            c.showPage()
            bp = find_art(art_dir, back_side, d)
            if bp:
                draw_art(c, 0, 0, BILL_W, BILL_H, bp, 6.5, 6.5, art_cache)
            elif same_both_sides:
                draw_front(c, 0, 0, BILL_W, BILL_H, d, bank, serial or "PM 12345678 A")
            else:
                c.setFillColor(PAPER)
                c.rect(0, 0, BILL_W, BILL_H, stroke=0, fill=1)
                wavy_fill(c, 0, 0, BILL_W, BILL_H, 4.0, HexColor("#D9E2D0"), 0.35)
                draw_back(c, 0, 0, BILL_W, BILL_H, d, bank)
            c.showPage()
        c.save()
        doc = fitz.open(tmp)
        dpi_note = 160 if layout == "1x3" else 220
        for k, d in enumerate(notes):
            doc[2 * k].get_pixmap(dpi=dpi_note).save(os.path.join(img, f"note_{d}_front.png"))
            doc[2 * k + 1].get_pixmap(dpi=dpi_note).save(os.path.join(img, f"note_{d}_back.png"))
        doc.close()

    doc = fitz.open(pdf)
    sheets = list(range(1, len(doc) // 2 + 1))
    sheet_meta = []
    for n in sheets:
        doc[2 * n - 2].get_pixmap(dpi=130).save(os.path.join(img, f"sheet_{n}_front.png"))
        doc[2 * n - 1].get_pixmap(dpi=130).save(os.path.join(img, f"sheet_{n}_back.png"))
        one = fitz.open()
        one.insert_pdf(doc, from_page=2 * n - 2, to_page=2 * n - 1)
        one.save(os.path.join(pdf_dir, f"sheet_{n}.pdf"))
        one.close()
        ch = chunks[n - 1] if n - 1 < len(chunks) else []
        breakdown = " · ".join(f"{fmt_val(d, unit)}×{ch.count(d)}" for d in sorted(set(ch)))
        sheet_meta.append(dict(n=n, mix=breakdown, total=sum(ch), pdf=f"{prefix}pdf/sheet_{n}.pdf"))
    doc.close()

    # 同步生成一张对位校准纸 PDF，方便直接一键打印校准
    cal_path = os.path.join(pdf_dir, "calibrate.pdf")
    cc = canvas.Canvas(cal_path, pagesize=letter)
    calibrate(cc, dx, dy)
    cc.save()

    made = datetime.now().strftime("%Y-%m-%d %H:%M")
    set_entry = dict(
        id=set_id or "default",
        name=set_name or bank,
        bank=bank,
        unit=unit,
        layout=layout,
        perSheet=COLS * ROWS,
        prefix=prefix,
        notes=notes,
        sheets=sheets,
        sheetMeta=sheet_meta,
        calibratePdf=f"{prefix}pdf/calibrate.pdf",
        counts={str(d): bills.count(d) for d in set(bills)},
        made=made,
    )

    if set_id:
        sets_list = [s for s in load_sets(out_dir) if s.get("id") != set_id]   # 画的工夫里别的套系可能写进来了
        sets_list.append(set_entry)
        sets_file = os.path.join(out_dir, "sets.json")
        sets_tmp = f"{sets_file}.{os.getpid()}.tmp"
        with open(sets_tmp, "w", encoding='utf-8') as f:
            json.dump(sets_list, f, ensure_ascii=False, indent=2)
        os.replace(sets_tmp, sets_file)
        payload = dict(sets=sets_list, active=set_id)
    else:
        payload = dict(sets=[set_entry], active=set_entry["id"])

    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gallery.html"), encoding='utf-8') as f:
        page = f.read()
    safe_json = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    page = page.replace("__DATA__", safe_json).replace("__BANK__", html.escape(set_name or bank))
    idx_file = os.path.join(out_dir, "index.html")
    idx_tmp = f"{idx_file}.{os.getpid()}.tmp"
    with open(idx_tmp, "w", encoding='utf-8') as f:
        f.write(page)
    os.replace(idx_tmp, idx_file)
    print("gallery:", os.path.join(out_dir, "index.html"))


if __name__ == "__main__":
    main()
