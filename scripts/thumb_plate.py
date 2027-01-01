"""サムネイルの赤い札（横長の帯に文字）"""
from thumb_lux import Lux

W = Lux.WHITE


def plate(L, txt, x, y, s, wid, center=False):
    h = s * 1.45
    x = x - wid / 2 if center else x
    k = h * .2
    L.plate([(x + k, y), (x + wid, y), (x + wid - k, y + h), (x, y + h)], "0xC80D18", "0xFFD54A", 8)
    L.text(txt, x + wid / 2, y + s * .27, s, W, "c", edge="0x3A0004", ew=max(6, int(s * .07)), maxw=wid - s)
