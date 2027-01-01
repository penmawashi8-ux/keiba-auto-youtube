#!/usr/bin/env python3
"""京都金杯2027（武豊騎手の史上初の記録）のサムネイル。記録の中身（5勝目）は書かず、動画で答える。
使い方: kinpai_thumbs.py <写真フォルダ> <フォント> <出力フォルダ>"""
import sys
from pathlib import Path

from thumb_lux import Lux
from thumb_plate import plate
from year_thumbs import TAKE, up

P, FONT, OUT = Path(sys.argv[1]).resolve(), sys.argv[2], Path(sys.argv[3])
W, G, R = Lux.WHITE, Lux.GOLD, Lux.RED


def make(w, h):
    L = Lux(w, h, FONT, FONT)
    if w > h:
        L.rays((40, 2, 8), (190, 20, 30), 0.25, 0.42, 24)
        L.cut(P / "taketaka_3.jpg", up(TAKE), 0.83, -330, 10, glow="0xFFC933")
        plate(L, "京都金杯", 760, 50, 150, 840)
        L.text("武豊が挑む", 750, 290, 190, W, edge="0x3A0006", ew=20, rim="0x1C1C1C", rw=8, skew=.05, maxw=1110)
        L.text("史上初", 750, 490, 390, G, edge="0x240C00", ew=30, rim="white", rw=10, glow="0xFFB000@0.9", skew=.05, maxw=1130)
        L.text("カギは馬番", 750, 862, 170, W, edge="0xC80D18", ew=18, rim="white", rw=8, skew=.05, maxw=860)
    else:
        L.rays((40, 2, 8), (190, 20, 30), 0.5, 0.27, 24)
        L.cut(P / "taketaka_3.jpg", up(TAKE), 0.80, -215, 215, glow="0xFFC933")
        L.shade("(Y/H-0.43)*5", (42, 0, 6))
        plate(L, "京都金杯", w // 2, 70, 130, 720, True)
        L.text("武豊が挑む", w // 2, 890, 195, W, "c", edge="0x3A0006", ew=20, rim="0x1C1C1C", rw=8, maxw=950)
        L.text("史上初", w // 2, 1110, 360, G, "c", edge="0x240C00", ew=28, rim="white", rw=10, glow="0xFFB000@0.9", maxw=970)
        L.text("カギは馬番", w // 2, 1480, 185, W, "c", edge="0xC80D18", ew=18, rim="white", rw=8, maxw=930)
    return L


for w, h in ((1920, 1080), (1080, 1920)):
    make(w, h).save(OUT / f"kinpai2027_{'long' if w > h else 'short'}.jpg")
