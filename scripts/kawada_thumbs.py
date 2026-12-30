#!/usr/bin/env python3
"""川田騎手のG1・2着記録の動画のサムネイル（記録の中身「2着7回」は書かない＝ユーザー指定）。使い方: kawada_thumbs.py <写真フォルダ> <フォント> <出力フォルダ>"""
import sys
from pathlib import Path

from thumb_lux import Lux

P, FONT, OUT = Path(sys.argv[1]).resolve(), sys.argv[2], Path(sys.argv[3])
W, G, R = Lux.WHITE, Lux.GOLD, Lux.RED
KAWADA = [(x + 560, y + 60) for x, y in [
    (258, 198), (259, 180), (269, 131), (291, 96), (326, 63), (366, 43), (405, 36), (445, 42), (484, 61), (514, 86), (539, 113), (559, 126), (569, 150), (569, 176), (589, 181), (587, 187), (556, 192), (556, 221), (526, 223),
    (523, 250), (510, 266), (511, 290), (508, 308), (497, 319), (491, 350), (479, 374), (455, 391), (442, 400), (470, 418), (496, 441), (504, 480), (514, 520), (522, 590), (539, 680), (549, 740), (561, 798),
    (500, 833), (478, 812), (467, 797), (443, 822), (434, 847), (400, 848), (379, 855), (370, 905), (362, 929), (300, 905), (200, 879), (120, 840), (70, 808), (65, 780), (68, 720), (82, 650), (106, 560), (109, 500), (141, 450),
    (191, 401), (271, 368), (286, 330), (300, 315), (298, 262), (284, 250), (263, 215)]]


def plate(L, txt, x, y, s, wid, center=False):
    h = s * 1.45
    x = x - wid / 2 if center else x
    k = h * .2
    L.plate([(x + k, y), (x + wid, y), (x + wid - k, y + h), (x, y + h)], "0xC80D18", "0xFFD54A", 8)
    L.text(txt, x + wid / 2, y + s * .27, s, W, "c", edge="0x3A0004", ew=max(6, int(s * .07)), maxw=wid - s)


def make(w, h):
    L = Lux(w, h, FONT, FONT)
    if w > h:
        L.rays((10, 6, 30), (92, 30, 150), 0.24, 0.42, 24)
        L.cut(P / "kawada_6.jpg", KAWADA, 1.31, -806, -92, glow="0xFFC933")
        L.shade("(X/W-0.36)*1.4")
        plate(L, "有馬記念2着の裏で", 760, 34, 122, 1120)
        L.text("川田将雅に", 760, 262, 190, W, edge="0x12063A", ew=20, rim="0xE01B22", rw=9, skew=.05, maxw=1110)
        L.text("40年で初", 740, 502, 390, G, edge="0x240C00", ew=30, rim="white", rw=10, glow="0xFFB000@0.9", skew=.05, maxw=1130)
        L.text("その記録とは？", 760, 850, 175, R, edge="white", ew=16, rim="black", rw=12, skew=.05, maxw=880)
    else:
        L.rays((10, 6, 30), (92, 30, 150), 0.5, 0.27, 24)
        L.cut(P / "kawada_6.jpg", KAWADA, 1.10, -485, 190, glow="0xFFC933")
        L.shade("(Y/H-0.42)*5")
        plate(L, "有馬記念2着の裏で", w // 2, 70, 104, 980, True)
        L.text("川田将雅に", w // 2, 885, 200, W, "c", edge="0x12063A", ew=20, rim="0xE01B22", rw=9, maxw=960)
        L.text("40年で初", w // 2, 1110, 360, G, "c", edge="0x240C00", ew=28, rim="white", rw=10, glow="0xFFB000@0.9", maxw=970)
        L.text("その記録とは？", w // 2, 1470, 200, R, "c", edge="white", ew=16, rim="black", rw=12, maxw=950)
    return L


for w, h in ((1920, 1080), (1080, 1920)):
    make(w, h).save(OUT / f"kawada2026_{'long' if w > h else 'short'}.jpg")
