#!/usr/bin/env python3
"""年間まとめ動画の凝ったサムネイル（横・ショート）。使い方: year_thumbs.py <写真フォルダ> <フォント> <出力フォルダ> [企画...]"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from thumb_lux import Lux

P, FONT, OUT = Path(sys.argv[1]).resolve(), sys.argv[2], Path(sys.argv[3])
# 切り抜きの輪郭（幅1200に縮めた写真の座標）
TAKE = [(443, 262), (444, 215), (455, 165), (478, 112), (515, 70), (553, 42), (570, 28), (584, 18), (602, 27), (650, 32), (700, 47), (740, 74), (773, 108), (815, 113), (832, 130), (838, 160), (836, 190), (843, 203), (838, 212), (804, 220),
        (801, 243), (780, 247), (783, 275), (779, 300), (772, 330), (774, 352), (765, 375), (755, 400), (748, 425), (738, 450), (735, 463), (790, 478), (860, 502), (885, 545), (903, 600), (925, 660), (935, 710), (950, 780), (966, 830),
        (968, 890), (973, 950), (968, 980), (930, 1010), (880, 1050), (820, 1080), (790, 1078), (800, 1112), (830, 1140), (862, 1200), (326, 1200), (330, 1150), (325, 1105), (270, 1078), (250, 1045), (246, 980), (243, 860), (246, 780),
        (262, 650), (285, 590), (318, 535), (380, 495), (470, 458), (490, 425), (512, 398), (520, 378), (506, 345), (502, 306), (460, 305)]
LEM = [(500, 95), (508, 60), (530, 35), (570, 12), (620, 3), (680, 11), (725, 26), (755, 56), (771, 95), (775, 140), (774, 200), (770, 240), (755, 270), (745, 285), (742, 330), (742, 385), (753, 427), (830, 455), (915, 499), (960, 545),
       (990, 600), (1006, 660), (1004, 745), (1015, 800), (1026, 860), (1036, 930), (1028, 980), (988, 1060), (958, 1120), (918, 1166), (914, 1225), (205, 1225), (197, 1100), (198, 1000), (203, 900), (203, 780), (212, 680), (232, 590),
       (270, 525), (330, 470), (420, 431), (500, 404), (520, 393), (521, 383), (517, 350), (505, 333), (492, 310), (484, 270), (479, 215), (484, 190), (484, 140), (493, 105)]
up = lambda pts: [(x * 1.6, y * 1.6) for x, y in pts]
W, G, R, B = Lux.WHITE, Lux.GOLD, Lux.RED, Lux.BLUE


def badge(L, x, y, s, center=False):
    """「2026年 総決算」の大きな赤い札。s は文字の大きさ、x は左端（center なら中央）"""
    w, h = s * 7.75, s * 1.42
    x = x - w / 2 if center else x
    k = h * .2
    L.plate([(x + k, y), (x + w, y), (x + w - k, y + h), (x, y + h)], "0xC80D18", "0xFFD54A", 8)
    L.text("2026年", x + s * .5, y + s * .27, s, G, edge="0x3A0004", ew=max(6, int(s * .07)), maxw=s * 3.75)
    L.text("総決算", x + s * 4.35, y + s * .27, s, W, edge="0x3A0004", ew=max(6, int(s * .07)), maxw=s * 3.0)


def slants(xs, top, bot, lean, gap):
    """斜めに切った縦長パネルの4点"""
    return [[(a + lean, top), (b + lean - gap, top), (b - gap, bot), (a, bot)] for a, b in zip(xs, xs[1:])]


def g1(w, h):
    L = Lux(w, h, FONT, FONT)
    if w > h:
        L.rays((20, 8, 2), (120, 62, 4), 0.5, 0.75, 26)
        for p, (f, fx, fy, z) in zip(slants([-150, 390, 900, 1410, 2000], -20, 640, 110, 14), (("embroidery_1", .80, .25, 1.35), ("croixdunord_2", .21, .1, 1.55), ("staranis_3", .05, .1, 1.3), ("rodeodrive_0", .72, .3, 1.35))):
            L.panel(P / f"{f}.jpg", p, fx, fy, z)
        L.shade("(Y/H-0.36)*2.6")
        badge(L, 40, 34, 138)
        L.text("G1全24レース", 60, 452, 178, W, edge="black", ew=20, rim="0xE01B22", rw=9, skew=.08, maxw=1500)
        L.text("28年ぶりの決着", 50, 712, 290, G, edge="0x240C00", ew=24, rim="white", rw=9, glow="0xFFB000@0.8", skew=.08, maxw=1800)
    else:
        L.rays((20, 8, 2), (120, 62, 4), 0.5, 0.6, 26)
        ps = [[(0, -10), (w, -10), (w, 330), (0, 480)], [(0, 494), (w, 344), (w, 700), (0, 850)], [(0, 864), (w, 714), (w, 1010), (0, 1160)]]
        for p, (f, fx, fy, z) in zip(ps, (("croixdunord_2", .1, .12, 1.3), ("embroidery_1", .85, .3, 1.15), ("rodeodrive_0", .8, .35, 1.15))):
            L.panel(P / f"{f}.jpg", p, fx, fy, z)
        L.shade("(Y/H-0.42)*6*gt(Y/H,0.42)")
        badge(L, w // 2, 880, 122, True)
        L.text("G1最多勝は", w // 2, 1085, 190, W, "c", edge="black", ew=18, rim="0xE01B22", rw=8, maxw=930)
        L.text("28年ぶり", w // 2, 1290, 290, G, "c", edge="0x240C00", ew=22, rim="white", rw=9, glow="0xFFB000@0.8", maxw=960)
        L.text("の決着", w // 2, 1535, 215, W, "c", edge="black", ew=18, rim="0xE01B22", rw=8)
    return L


def take(w, h):
    L = Lux(w, h, FONT, FONT)
    if w > h:
        L.rays((4, 10, 46), (24, 86, 205), 0.27, 0.42, 24)
        L.shade("(X/W-0.36)*1.5")
        L.cut(P / "taketaka_3.jpg", up(TAKE), 0.83, -330, 10, glow="0xFFC933")
        badge(L, 770, 30, 136)
        L.text("武豊の単勝を", 760, 256, 200, W, edge="0x06103A", ew=20, rim="0x2F7BFF", rw=9, skew=.06, maxw=1110)
        n = L.text("571", 745, 462, 350, G, edge="0x240C00", ew=24, rim="white", rw=9, glow="0xFFB000@0.8", skew=.06, maxw=760)
        L.text("レース", 745 + n[0] + 40, 620, 150, G, edge="0x240C00", ew=18, rim="white", rw=7, skew=.06, maxw=1920 - 745 - n[0] - 80)
        L.text("全部買ったら？", 748, 800, 200, R, edge="white", ew=16, rim="black", rw=12, skew=.06, maxw=1110)
    else:
        L.rays((4, 10, 46), (24, 86, 205), 0.52, 0.27, 24)
        L.cut(P / "taketaka_3.jpg", up(TAKE), 0.80, -215, 215, glow="0xFFC933")
        L.shade("(Y/H-0.43)*5")
        badge(L, w // 2, 70, 122, True)
        L.text("武豊の単勝を", w // 2, 900, 200, W, "c", edge="0x06103A", ew=20, rim="0x2F7BFF", rw=9, maxw=950)
        L.text("571", 50, 1110, 400, G, edge="0x240C00", ew=24, rim="white", rw=10, glow="0xFFB000@0.8", maxw=640)
        L.text("レース", 1035, 1255, 140, G, "r", edge="0x240C00", ew=16, rim="white", rw=7, maxw=330)
        L.text("全部買ったら？", w // 2, 1470, 205, R, "c", edge="white", ew=15, rim="black", rw=12, maxw=950)
    return L


def payout(w, h):
    L = Lux(w, h, FONT, FONT)
    if w > h:
        L.rays((52, 0, 6), (225, 95, 0), 0.5, 0.46, 28)
        L.photo(P / "staranis_0.jpg", .5, .75, 1.3, "eq=contrast=1.35:saturation=0.5:brightness=-0.08,colorbalance=rs=.35:gs=.02:bs=-.35", .42)
        L.shade("(Y/H-0.5)*1.5")
        badge(L, 36, 48, 122)
        L.text("100円が", 1855, 66, 170, W, "r", edge="black", ew=20, rim="0xE01B22", rw=9, skew=.08)
        L.text("5836万円", w // 2 - 10, 318, 470, G, "c", edge="0x240C00", ew=28, rim="white", rw=11, glow="0xFFB000@0.9", skew=.05, maxw=1810)
        L.plate([(70, 812), (1650, 812), (1610, 1030), (30, 1030)], "0xC80D18", "0xFFD54A", 8)
        L.text("JRA史上最高配当", 835, 846, 180, W, "c", edge="0x5A0008", ew=8, maxw=1470)
    else:
        L.rays((52, 0, 6), (225, 95, 0), 0.5, 0.58, 28)
        L.panel(P / "staranis_0.jpg", [(-10, -10), (1090, -10), (1090, 560), (-10, 700)], .42, .8, 1.25)
        badge(L, w // 2, 555, 122, True)
        L.text("100円が", w // 2, 770, 200, W, "c", edge="black", ew=20, rim="0xE01B22", rw=9)
        L.text("5836", w // 2, 990, 400, G, "c", edge="0x240C00", ew=26, rim="white", rw=10, glow="0xFFB000@0.9", maxw=960)
        L.text("万円", w // 2, 1300, 220, G, "c", edge="0x240C00", ew=22, rim="white", rw=9)
        L.plate([(90, 1552), (1030, 1552), (990, 1682), (50, 1682)], "0xC80D18", "0xFFD54A", 7)
        L.text("JRA史上最高配当", w // 2, 1578, 105, W, "c", edge="0x5A0008", ew=6, maxw=850)
    return L


def jockey(w, h):
    L = Lux(w, h, FONT, FONT)
    if w > h:
        L.rays((38, 14, 0), (196, 104, 4), 0.74, 0.55, 26)
        L.plate([(-20, -20), (905, -20), (655, 1100), (-20, 1100)], "0x0B2A48", "0xFFD54A", 8)
        L.cut(P / "lemaire_0.jpg", up(LEM), 0.56, -140, 335, "eq=contrast=1.05:saturation=0.75:brightness=-0.03", glow="0x3BA7FF")
        L.shade("gt(Y/H,0.66)*(Y/H-0.66)*3.2*lt(X,W*0.47-Y*0.23)")
        L.text("最多勝ルメール", 40, 772, 96, W, edge="0x06203A", ew=12, maxw=640)
        L.text("74.4%", 36, 880, 170, B, edge="0x04162A", ew=16, rim="white", rw=6, maxw=620)
        L.shade("gt(Y/H,0)*(0.33-Y/H)*5")
        L.text("単勝の回収率 1位は誰？", w // 2, 196, 150, W, "c", edge="black", ew=18, rim="0xE01B22", rw=9, maxw=1840)
        badge(L, w // 2, 20, 108, True)
        L.text("？", 1330, 372, 330, R, "c", edge="white", ew=20, rim="black", rw=12, glow="0xFF2A10@0.7")
        L.text("156.2%", 1310, 742, 270, G, "c", edge="0x240C00", ew=24, rim="white", rw=10, glow="0xFFB000@0.9", skew=.05, maxw=1110)
    else:
        L.rays((38, 14, 0), (196, 104, 4), 0.5, 0.62, 26)
        L.plate([(-20, -20), (1100, -20), (1100, 700), (-20, 930)], "0x0B2A48", "0xFFD54A", 8)
        L.cut(P / "lemaire_0.jpg", up(LEM), 0.54, -190, 130, "crop=iw:ih,eq=contrast=1.05:saturation=0.75:brightness=-0.03", glow="0x3BA7FF")
        L.plate([(-20, 940), (1100, 710), (1100, 1960), (-20, 1960)], "0x1A0900", "0xFFD54A", 8)
        L.shade("gt(Y,H*0.375+0.2*(W-X))*0.9*(1-hypot((X-W*0.5)/W,(Y-H*0.66)/H*1.7)*1.5)", (190, 100, 4))
        L.text("最多勝", 1040, 250, 120, W, "r", edge="0x06203A", ew=12)
        L.text("ルメール", 1040, 385, 115, W, "r", edge="0x06203A", ew=12)
        L.text("74.4%", 1045, 535, 165, B, "r", edge="0x04162A", ew=14, rim="white", rw=6)
        badge(L, w // 2, 790, 118, True)
        L.text("回収率1位は", w // 2, 1010, 185, W, "c", edge="black", ew=18, rim="0xE01B22", rw=8, maxw=930)
        L.text("156.2%", w // 2, 1200, 290, G, "c", edge="0x240C00", ew=22, rim="white", rw=10, glow="0xFFB000@0.9", maxw=960)
        L.text("誰？", w // 2, 1460, 270, R, "c", edge="white", ew=16, rim="black", rw=12)
    return L


jobs = [(e, s) for e in (sys.argv[4:] or ["g1", "take", "payout", "jockey"]) for s in ((1920, 1080), (1080, 1920))]


def run(j):
    e, (w, h) = j
    globals()[e](w, h).save(OUT / f"year2026_{e}_{'long' if w > h else 'short'}.jpg")


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(run, jobs))
