"""中山の大障害コース（障害4100m）の形。sim_cg_jump.py と race3d.py（Blender）の両方から使う（標準ライブラリだけ）。

もとにした資料: JRA公式の中山競馬場コース平面図・コース紹介（各号障害の種類と高さ・幅、4100mの進み方）。
平面図から読み取った点を、CG の内回りコース（長円）に合わせて置いている。測量図ではないので、細かい寸法は実物と違う。
坂路の深さは公表値（1号 3.57m・2号 5.30m・3号 4.74m。襷が2号、左右の割り当ては推定）。

座標: x 右・y 上（スタンドは下＝y がマイナスの側）。P(u, off) の u はスタートからの距離[m]、off は進む向きの右端から左へ[m]
"""
import math

WIDTH = 20.0                       # 走る幅[m]
DIST = 4100.0


def _px(x, y):
    """平面図（2倍に拡大したもの）のピクセル → CG の座標[m]"""
    return ((x - 608) / 1.23, -(y - 435) / 1.07)


# 区間（平面図のピクセル）。名前つきの点のかたまりをつないで、コース全体の通り道にする
START = [(824, 232)]
RSIDE = [(857, 285), (890, 338), (922, 393), (940, 440), (934, 488), (905, 527), (860, 547)]      # 3〜4コーナーの内側（右回りの向き）
HOME = [(800, 553), (720, 554), (618, 553), (550, 552), (485, 551), (432, 547)]                  # スタンド前の内側（右→左）
LSIDE = [(398, 522), (383, 480), (361, 380), (343, 300), (326, 232)]                             # 1〜2コーナーの内側
LBANK = [(317, 190), (317, 140), (340, 97)]                                                      # 左の坂路
TOP_L = [(395, 74), (460, 79)]
TASUKI_IN_L = [(505, 92), (540, 122), (558, 165)]                                                # 左から襷へ
TASUKI = [(561, 215), (570, 270), (588, 320)]
BAMBOO = [(613, 362), (637, 410), (661, 462), (690, 510), (735, 543), (790, 553)]                # 大竹柵を通って右へ
RBANK = [(808, 200), (790, 172), (755, 146)]                                                     # 右の坂路（左回りの向き）
TASUKI_IN_R = [(700, 128), (650, 116), (607, 124), (574, 158)]                                   # 右から襷へ
HEDGE = [(597, 362), (607, 402), (616, 445), (608, 495), (580, 532), (535, 550)]                 # 大いけ垣を通って左へ
TOP_R = [(520, 93), (569, 106), (640, 120), (700, 130)]
FINAL = [(857, 285), (890, 338), (922, 393), (940, 440), (938, 500), (910, 560), (860, 605), (790, 622), (700, 624), (560, 624), (470, 624),
         (417, 624), (343, 612), (265, 568), (212, 490), (205, 420)]

ROUTE = (START + RSIDE + HOME + LSIDE + LBANK + TOP_L + TASUKI_IN_L + TASUKI + BAMBOO + RSIDE[::-1][:-1] + [(857, 285), (822, 226)] + RBANK
         + TASUKI_IN_R + TASUKI + HEDGE + HOME[4:] + LSIDE + LBANK + TOP_L + TOP_R + RBANK[::-1] + [(822, 226)] + FINAL)
GOAL_X = _px(470, 0)[0]
# 通り道の網（重ねて描かないよう、1回ずつ）: (点の列, 描く高さの差)
NET = [(RSIDE + HOME + LSIDE + LBANK + TOP_L + TOP_R + RBANK[::-1] + [(822, 226)] + RSIDE[:1], 0.0),
       (TOP_L + TASUKI_IN_L + TASUKI + BAMBOO + RSIDE[::-1][:2], 0.02),
       (TOP_R[::-1][:1] + TASUKI_IN_R[1:] + TASUKI + HEDGE + HOME[4:], 0.04),
       (RSIDE[2:4] + FINAL[4:7], 0.03)]
# 外回りの芝コース（奥のふくらみ）
OUTER_TURF = [(205, 330), (222, 235), (262, 135), (320, 68), (405, 36), (520, 48), (650, 82), (770, 135), (880, 210), (965, 300), (1010, 380), (1020, 440)]

# 障害: (平面図の位置, 号, 名前, 種類, 高さ, 幅, 飛ぶ順番の説明)
FENCES = [((922, 393), 5, "いけ垣", "hedge2", 1.4, 2.4), ((618, 553), 1, "水ごう", "water", 1.2, 3.7),
          ((485, 551), 2, "いけ垣", "hedge", 1.4, 2.4), ((361, 380), 3, "いけ垣", "hedge", 1.4, 2.3),
          ((637, 410), 6, "大竹柵", "bamboo", 1.6, 2.05), ((607, 402), 7, "大いけ垣", "hedge", 1.6, 2.4),
          ((569, 106), 4, "竹柵", "bamboo", 1.3, 1.6)]
# 坂路（下って上る谷）: (中心, 向き（この線に沿って下る）, 長さ, 幅, 深さ)
VALLEYS = [((316, 165), (317, 215), (322, 115), 3.57), ((564, 178), (561, 226), (560, 128), 5.3), ((794, 178), (818, 216), (762, 150), 4.74)]


def spline(pts, step=1.0, smooth=9):
    """点をなめらかにつなぎ、step[m]ごとの点の列にする"""
    q = [_px(*p) for p in pts]
    q = [q[0]] + [b for a, b in zip(q, q[1:]) if math.dist(a, b) > 0.5]
    e = [(2 * q[0][0] - q[1][0], 2 * q[0][1] - q[1][1])] + q + [(2 * q[-1][0] - q[-2][0], 2 * q[-1][1] - q[-2][1])]
    out = []
    for i in range(1, len(e) - 2):
        p0, p1, p2, p3 = e[i - 1:i + 3]
        t = [0.0]
        for a, b in ((p0, p1), (p1, p2), (p2, p3)):
            t.append(t[-1] + math.dist(a, b) ** 0.5)
        n = max(int(math.dist(p1, p2) / 0.5), 2)
        for k in range(n):
            x = t[1] + (t[2] - t[1]) * k / n
            mix = lambda a, b, ta, tb: tuple(a[c] * (tb - x) / (tb - ta) + b[c] * (x - ta) / (tb - ta) for c in (0, 1))   # noqa: E731
            a1, a2, a3 = mix(p0, p1, t[0], t[1]), mix(p1, p2, t[1], t[2]), mix(p2, p3, t[2], t[3])
            b1, b2 = mix(a1, a2, t[0], t[2]), mix(a2, a3, t[1], t[3])
            out.append(mix(b1, b2, t[1], t[2]))
    out.append(e[-2])

    def even(ps, st):
        acc, res = 0.0, [ps[0]]
        for a, b in zip(ps, ps[1:]):
            d = math.dist(a, b)
            while acc + d >= st:
                u = (st - acc) / d
                a = (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)
                res.append(a)
                d = math.dist(a, b)
                acc = 0.0
            acc += d
        return res
    r = even(out, step)
    for _ in range(2):                                        # 角をならす
        r = [tuple(sum(r[j][c] for j in range(max(0, i - smooth), min(len(r), i + smooth + 1))) /
                   (min(len(r), i + smooth + 1) - max(0, i - smooth)) for c in (0, 1)) if smooth <= i < len(r) - smooth else r[i]
             for i in range(len(r))]
    return even(r, step)


def ground(x, y):
    """地面の高さ[m]（坂路の谷）"""
    z = 0.0
    for c, a, b, dep in VALLEYS:
        (cx, cy), (ax, ay), (bx, by) = _px(*c), _px(*a), _px(*b)
        L = math.dist((ax, ay), (bx, by))
        ux, uy = (bx - ax) / L, (by - ay) / L
        dx, dy = x - (ax + bx) / 2, y - (ay + by) / 2
        t, w = (dx * ux + dy * uy) / (L / 2), abs(-dx * uy + dy * ux)
        if abs(t) < 1:
            z -= dep * (0.5 + 0.5 * math.cos(math.pi * t)) ** 0.8 * (1 - _sm((w - 19) / 14))
    return z


def _sm(v):
    v = min(max(v, 0.0), 1.0)
    return v * v * (3 - 2 * v)


_L = spline(ROUTE)
_end = min((i for i in range(len(_L) - 700, len(_L)) if _L[i][1] < -165), key=lambda i: abs(_L[i][0] - GOAL_X))       # ゴール板の真横になる点
K = _end / DIST                    # CG の道のり ÷ 公式の距離（1に近いほど実寸に近い）


def centre(u):
    x = min(max(u * K, 0.0), len(_L) - 1.001)
    i = int(x)
    f = x - i
    return _L[i][0] + (_L[i + 1][0] - _L[i][0]) * f, _L[i][1] + (_L[i + 1][1] - _L[i][1]) * f


def direction(u):
    a, b = centre(max(u - 1.5, 0.0)), centre(u + 1.5)
    return math.atan2(b[1] - a[1], b[0] - a[0])


def P(u, off=WIDTH / 2, z=0.0, floor=True):
    """コース上の点。floor=False なら z は谷を無視した高さ（カメラ用）"""
    if u < 0:                                                 # スタート前はまっすぐ手前へのばす
        h = direction(0)
        c = centre(0)
        c = (c[0] + u * K * math.cos(h), c[1] + u * K * math.sin(h))
    else:
        h, c = direction(u), centre(u)
    o = off - WIDTH / 2
    x, y = c[0] - math.sin(h) * o, c[1] + math.cos(h) * o
    return [x, y, z + (ground(x, y) if floor else 0.0)]


def corner_cam(lead, short):
    """3〜4コーナーを外の高い所から。先頭の先を同じ速さで進み、先頭と追う組が一緒に入る所へ向ける。戻り値は (位置, 向き, レンズ)"""
    return P(lead + 30, WIDTH + 16, 11, floor=False), P(lead - (3 if short else 11), WIDTH / 2 - 4, 0.6), 44 if short else 42


def jumps():
    """飛ぶ順の障害: [{"u": スタートからの距離, "no": 号, "name", "kind", "h", "w"}]"""
    out = []
    for p, no, name, kind, h, w in FENCES:
        q = _px(*p)
        d = [math.dist(q, _L[i]) for i in range(_end)]
        i = 0
        while i < len(d):
            if d[i] < 6:
                j = i
                while j + 1 < len(d) and d[j + 1] < 6:
                    j += 1
                k = min(range(i, j + 1), key=lambda m: d[m])
                out.append({"u": k / K, "no": no, "name": name, "kind": kind, "h": h, "w": w})
                i = j
            i += 1
    return sorted(out, key=lambda f: f["u"])


if __name__ == "__main__":
    print("CG上の道のり", _end, "m / K", round(K, 3))
    for n, f in enumerate(jumps(), 1):
        print(n, round(f["u"]), f["no"], f["name"])
    zs = [(u, ground(*centre(u))) for u in range(0, 4100, 5)]
    print("坂路", [u for (u, z), (_, a), (_, b) in zip(zs[1:], zs, zs[2:]) if z < -2 and z <= a and z < b])
