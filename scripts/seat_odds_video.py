#!/usr/bin/env python3
"""有馬記念の指定席の抽選倍率（JRA公式）の動画（横 1920×1080 と ショート 1080×1920）とサムネを作る。

入力: data/seat_odds/arima.json（JRA「抽選発売申込状況」の数字。ここに無い数字は使わない）
出力: sim/seat_arima2026_long.mp4, sim/seat_arima2026_short.mp4, sim/seat_arima2026_thumb.jpg,
      sim/seat_arima2026_short_thumb.jpg, sim/seat_arima2026_meta.json, 確認用フレーム

タイトルは「何倍？」と伏せるので、答え（ボックスシート 505.2倍）は横もショートも必ず動画の中で出す。
馬のオッズとは比べない（ユーザーの指示）。
使い方: python scripts/seat_odds_video.py [--no-voice]
Pillow / numpy / drawbox は使わない。
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from race_trend_video import (FPS, GREEN, INK, LINE, PAPER, RED, SUB, WHITE, Scene, speaker)  # noqa: E402,F401
from sire_ranking_video import Text, fit, run  # noqa: E402
from sim_dream_race import find_font  # noqa: E402

SIM = Path("sim")
PRE = "seat_arima2026"
YEL = "0xFFE400"
SRC = "出典：JRA「指定席・入場券ネット予約 抽選発売申込状況」（一般抽選）"


def load():
    cfg = json.loads(Path("data/seat_odds/arima.json").read_text(encoding="utf-8"))
    now = cfg["2026"]["arima"]
    seats = dict(now["seat"])
    sm = now["smart"]
    low_k = min(sm, key=sm.get)
    blk = {"A": "A", "B": "B", "C": "C", "D": "D", "E": "E", "F": "F"}
    smart_name = f"スマートシート{blk[low_k[0]]}ブロック{low_k[1]}階"
    box = seats.pop("ボックスシート")
    seats.pop("車椅子席", None)   # 車椅子席は別枠なので「一番入りやすい席」の比べには入れない
    rows = sorted(seats.items(), key=lambda x: x[1]) + [(smart_name, sm[low_k])]
    rows = sorted(rows, key=lambda x: x[1])
    hist = {int(y): v for y, v in cfg["years"].items()}
    if hist[2026]["box"] != box or hist[2025]["box"] != cfg["2025"]["arima"]["seat"]["ボックスシート"]:
        raise SystemExit("years の数字が本体の表と合わない")
    d = {
        "box": box, "rows": rows, "smart_low": (smart_name, sm[low_k]),
        "hopeful": cfg["2026"]["hopeful"]["seat"], "now": now["seat"], "prev": cfg["2025"]["arima"]["seat"],
        "hist": dict(sorted(hist.items())), "photo": cfg.get("photo"),
        "senko": {int(y): v["seats"] for y, v in sorted(cfg.get("senko", {}).items())},
    }
    return d


def n1(v: float) -> str:
    return f"{v:.1f}"


def say_num(v: float) -> str:
    s = f"{v:.1f}"
    a, b = s.split(".")
    return f"{a}倍" if b == "0" else f"{a}てん{b}倍"


def dim(s):
    """写真を暗くして文字を読みやすくする（色の板の半透明は overlay で不透明になるので eq で暗くする）"""
    s.chains.append(f"[{s.cur}]eq=brightness=-0.28:saturation=0.8[dim{s.k}]")
    s.cur = f"dim{s.k}"


def teaser(d):
    """サムネ用：過去の年の数字（答えの今年の数字は伏せる）"""
    v = d["hist"][2022]
    return f"{v['horses'][0]}の年は{n1(v['box'])}倍"


# ---------------------------------------------------------------- 横動画
def L_title(d, dur, out, T, work, photo=None):
    s = Scene(1920, 1080, dur, T, work)
    if photo:
        s.photo(photo[0], 1920, 1080, 0, 0, photo[1].get("x", 0.5), photo[1].get("y", 0.5))
        dim(s)
    s.text(" 有馬記念2026 ", 100, 150, 70, WHITE, box="0xD7261E")
    c = WHITE if photo else INK
    s.text("中山競馬場の指定席", 100, 330, 120, c, at=0.3)
    s.text("抽選倍率を全部並べました", 100, 490, 110, c, at=0.6)
    s.text("一番取れない席は 何倍？", 100, 700, 120, YEL if photo else RED, at=1.0)
    s.text(SRC, 100, 990, 30, WHITE if photo else SUB)
    if photo:
        s.text(f"Photo: {photo[2]['author'][:50]} / {photo[2]['license']}（Wikimedia Commons）", 1100, 1040, 22, WHITE)
    s.render(out)


def L_bars(d, dur, out, T, work):
    s = Scene(1920, 1080, dur, T, work)
    s.text("有馬記念2026 指定席の倍率（低い順）", 100, 50, 60, GREEN)
    rows = d["rows"]
    x0, y0, rh, maxw = 640, 160, 80, 1000
    top = max(v for _, v in rows)
    for j, (name, v) in enumerate(rows):
        y = y0 + j * rh
        at = 0.4 + 0.55 * j
        w = max(int(maxw * v / top), 10)
        s.rect("0x9DB8A8" if j < len(rows) - 1 else GREEN, w, 56, x0, y, at=at)
        s.text(name, 100, y + 8, 40, INK, at=at, maxw=520)
        s.text(f"{n1(v)}倍", x0 + w + 20, y + 6, 46, INK, at=at + 0.6)
    y = y0 + len(rows) * rh
    s.text("ボックスシート", 100, y + 8, 40, RED, at=0.4 + 0.55 * len(rows))
    s.text("？？？", x0, y + 4, 50, RED, at=0.4 + 0.55 * len(rows))
    s.text(SRC, 100, 1010, 28, SUB)
    s.render(out)


def L_box(d, dur, out, T, work):
    s = Scene(1920, 1080, dur, T, work)
    s.text("一番取れない席", "(w-text_w)/2", 150, 80, INK)
    s.text(" ボックスシート ", "(w-text_w)/2", 290, 90, WHITE, box=GREEN, at=0.3)
    s.text(f"{n1(d['box'])}倍", "(w-text_w)/2", 470, 300, RED, at=0.9)
    s.text(f"2番目に高い席（{d['rows'][-1][0]} {n1(d['rows'][-1][1])}倍）の約{d['box'] / d['rows'][-1][1]:.0f}倍",
           "(w-text_w)/2", 860, 50, INK, at=1.8, maxw=1700)
    s.text(SRC, 100, 1010, 28, SUB)
    s.render(out)


def L_hopeful(d, dur, out, T, work):
    s = Scene(1920, 1080, dur, T, work)
    s.text("前の日のホープフルステークスと比べると", 100, 50, 64, INK)
    keys = ["G-Seat", "A-Seat", "B-Seat", "ボックスシート"]
    s.text("ホープフルS（12/26）", 760, 170, 44, SUB)
    s.text("有馬記念（12/27）", 1320, 170, 44, RED)
    for j, k in enumerate(keys):
        y = 270 + j * 150
        at = 0.4 + 0.6 * j
        if j % 2 == 0:
            s.rect("0xE8E2D5", 1720, 130, 100, y - 30)
        s.text(k, 140, y, 60, INK, at=at)
        s.text(f"{n1(d['hopeful'][k])}倍", 800, y, 64, SUB, at=at)
        s.text(f"{n1(d['now'][k])}倍", 1340, y, 72 if k != "ボックスシート" else 80, RED, at=at + 0.3)
    s.text(f"同じボックスシートでも 約{d['box'] / d['hopeful']['ボックスシート']:.1f}倍 取りにくい", 100, 900, 60, RED,
           at=3.2, maxw=1720)
    s.text(SRC, 100, 1010, 28, SUB)
    s.render(out)


def L_years(d, dur, out, T, work):
    """年ごとに、その年に出ていた主な馬とボックスシートの倍率を並べる"""
    s = Scene(1920, 1080, dur, T, work)
    s.text("こんな馬が出た年の ボックスシートの倍率", 100, 40, 60, INK)
    hist = d["hist"]
    n = len(hist)
    cw = 1720 // n
    top = max(v["box"] for v in hist.values())
    base = 600
    for j, (y, v) in enumerate(hist.items()):
        x = 100 + j * cw
        at = 0.5 + 2.2 * j
        now = y == 2026
        h = max(int(380 * v["box"] / top), 8)
        s.rect(RED if now else "0x9DB8A8", cw - 60, h, x + 30, base - h, at=at + 1.2)
        s.text(f"{n1(v['box'])}倍", f"{x}+({cw}-text_w)/2", base - h - 66, 54, RED if now else INK, at=at + 1.2,
               maxw=cw - 10)
        s.text(f"{y}年", f"{x}+({cw}-text_w)/2", base + 24, 50, RED if now else INK, at=at)
        s.text("主な登録馬" if now else "主な出走馬", f"{x}+({cw}-text_w)/2", base + 100, 30, SUB, at=at)
        for k, nm in enumerate(v["horses"]):
            s.text(nm, f"{x}+({cw}-text_w)/2", base + 150 + k * 56, 36, INK, at=at + 0.2 + 0.15 * k, maxw=cw - 24)
    s.rect(LINE, 1720, 4, 100, base)
    s.text("出典：JRA 抽選発売申込状況（一般抽選）。2021・22年は Internet Archive の保存ページ、2023・24年は netkeiba の記事（JRA発表の数字）",
           100, 1010, 26, SUB, maxw=1720)
    s.render(out)


def L_seat_years(d, dur, out, T, work):
    """ボックスシート以外の席も、年ごとの倍率を表で並べる（各席で一番高い年を赤）"""
    s = Scene(1920, 1080, dur, T, work)
    s.text("ボックス以外の席も 年ごとに比べると", 100, 40, 60, INK)
    hist = d["hist"]
    years = list(hist)
    seats = list(hist[years[-1]]["seats"])
    x0, cw, y0, rh = 470, 235, 170, 118
    for j, y in enumerate(years):
        s.text(f"{y}年", f"{x0 + j * cw}+({cw}-text_w)/2", y0, 44, RED if y == 2026 else SUB)
    for i, k in enumerate(seats):
        yy = y0 + 80 + i * rh
        at = 0.4 + 0.5 * i
        if i % 2 == 0:
            s.rect("0xE8E2D5", 1720, rh - 8, 100, yy - 24)
        s.text(k, 120, yy, 50, INK, at=at, maxw=330)
        vals = [hist[y]["seats"][k] for y in years]
        top = max(vals)
        for j, v in enumerate(vals):
            s.text(f"{n1(v)}", f"{x0 + j * cw}+({cw}-text_w)/2", yy - 4, 58, RED if v == top else INK, at=at)
    s.text("赤：その席で6年のうち一番高い倍率　※2021年は席数が少ない年（A-Seat 508席、2022年は1024席）", 100, 960, 34, RED,
           maxw=1720)
    s.text("出典：JRA 抽選発売申込状況（一般抽選）・Internet Archive・netkeiba", 100, 1010, 26, SUB)
    s.render(out)


def L_senko(d, dur, out, T, work):
    """JRAカード会員の先行抽選：今年の先行と一般の比べ（左）と、先行のボックスシートの年ごとの倍率（右）"""
    s = Scene(1920, 1080, dur, T, work)
    s.text("先行抽選（JRAカード会員）でも比べると", 100, 40, 60, INK)
    sk = d["senko"]
    now = sk[2026]
    gen = d["hist"][2026]["seats"]
    keys = ["G-Seat", "K-Seat", "A-Seat", "V-Seat", "B-Seat", "ボックスシート"]
    s.text("今年", 100, 150, 44, RED)
    s.text("先行", 520, 150, 44, SUB)
    s.text("一般", 780, 150, 44, RED)
    for i, k in enumerate(keys):
        y = 230 + i * 100
        at = 0.3 + 0.35 * i
        if i % 2 == 0:
            s.rect("0xE8E2D5", 900, 90, 80, y - 20)
        nk = k if k in now else "K-Seat（キングシート）"
        s.text(k, 100, y, 46, INK, at=at, maxw=380)
        s.text(n1(now.get(nk, now.get(k))), 520, y, 52, SUB, at=at)
        s.text(n1(gen[k]), 780, y, 56, RED, at=at + 0.2)
    s.rect(LINE, 4, 700, 1040, 150)
    s.text("先行のボックスシート", 1110, 150, 44, INK, at=2.6)
    ys = list(sk)
    top = max(sk[y]["ボックスシート"] for y in ys)
    for j, y in enumerate(ys):
        v = sk[y]["ボックスシート"]
        yy = 260 + j * 170
        at = 2.9 + 0.6 * j
        w = max(int(520 * v / top), 10)
        s.text(f"{y}年", 1110, yy, 44, RED if y == 2026 else INK, at=at)
        s.rect(RED if y == 2026 else "0x9DB8A8", w, 50, 1110, yy + 64, at=at)
        s.text(f"{n1(v)}倍", 1110 + w + 20, yy + 58, 52, RED if y == 2026 else INK, at=at)
    s.text("※先行抽選は土曜更新の途中経過。2022・2024・2025年は確かな数字が見つからないため省略", 100, 960, 30, SUB, maxw=1720)
    s.text("出典：JRA 抽選発売申込状況（Internet Archive の保存ページ）", 100, 1010, 26, SUB)
    s.render(out)


def S_years(d, dur, out, T, work):
    s = Scene(1080, 1920, dur, T, work)
    s.text("こんな馬が出た年は", "(w-text_w)/2", 220, 76, INK)
    s.text("ボックスシート何倍だった？", "(w-text_w)/2", 320, 64, INK)
    hist = d["hist"]
    for j, (y, v) in enumerate(hist.items()):
        yy = 470 + j * 215
        at = 0.3 + 1.6 * j
        now = y == 2026
        if j % 2 == 0:
            s.rect("0xE8E2D5", 1000, 200, 40, yy - 16)
        s.text(f"{y}年", 80, yy, 54, RED if now else INK, at=at)
        s.text(f"{n1(v['box'])}倍", "w-text_w-80", yy - 8, 84, RED if now else INK, at=at + 0.6)
        s.text("・".join(v["horses"][:3]) + ("（登録馬）" if now else ""), 80, yy + 100, 38, SUB, at=at + 0.2, maxw=920)
    s.text("出典：JRA 抽選発売申込状況・netkeiba（一般抽選）", "(w-text_w)/2", 1800, 32, SUB)
    s.render(out)


def L_prev(d, dur, out, T, work):
    s = Scene(1920, 1080, dur, T, work)
    s.text("去年の有馬記念と比べると（同じ席だけ）", 100, 50, 60, INK)
    keys = [k for k in d["prev"] if k in d["now"] or k.replace("K-Seat", "K-Seat（キングシート）") in d["now"]]
    s.text("2025年", 900, 160, 44, SUB)
    s.text("2026年", 1340, 160, 44, RED)
    up = 0
    for j, k in enumerate(keys):
        k2 = k if k in d["now"] else "K-Seat（キングシート）"
        a, b = d["prev"][k], d["now"][k2]
        up += b > a
        y = 240 + j * 100
        at = 0.3 + 0.35 * j
        s.text(k, 140, y, 50, INK, at=at)
        s.text(f"{n1(a)}倍", 900, y, 52, SUB, at=at)
        s.text(f"{n1(b)}倍", 1340, y, 56, RED if b > a else GREEN, at=at)
        s.text("↑" if b > a else "↓", 1640, y, 56, RED if b > a else GREEN, at=at)
    s.text(f"{len(keys)}種類のうち {up}種類で倍率が上がった", 100, 960, 54, RED, at=0.3 + 0.35 * len(keys) + 0.5)
    s.render(out)
    return up, len(keys)


def L_summary(d, dur, out, T, work):
    s = Scene(1920, 1080, dur, T, work)
    s.text("まとめ 有馬記念2026 指定席の抽選倍率", 100, 60, 64, GREEN)
    lines = [f"一番取れない席：ボックスシート {n1(d['box'])}倍",
             f"一番入りやすい席でも：{d['rows'][0][0]} {n1(d['rows'][0][1])}倍",
             f"前日のホープフルSのボックスシート：{n1(d['hopeful']['ボックスシート'])}倍",
             f"去年の有馬記念のボックスシート：{n1(d['prev']['ボックスシート'])}倍"]
    for j, ln in enumerate(lines):
        s.text(ln, 120, 220 + j * 130, 60, RED if j == 0 else INK, at=0.3 + 0.4 * j, maxw=1680)
    s.text("※倍率はJRAが発表した一般抽選の応募状況（申込締切は12月17日）", 120, 820, 40, SUB, maxw=1680)
    s.text(SRC, 120, 1000, 30, SUB)
    s.render(out)


# ---------------------------------------------------------------- ショート
def S_title(d, dur, out, T, work, photo=None):
    s = Scene(1080, 1920, dur, T, work)
    if photo:
        s.photo(photo[0], 1080, 1920, 0, 0, photo[1].get("short_x", 0.5), 0.5)
        dim(s)
    c = WHITE if photo else INK
    s.text(" 有馬記念2026 ", "(w-text_w)/2", 420, 80, WHITE, box="0xD7261E")
    s.text("指定席の抽選倍率", "(w-text_w)/2", 620, 104, c, at=0.2)
    s.text("一番取れない席は", "(w-text_w)/2", 900, 96, c, at=0.5)
    s.text("何倍？", "(w-text_w)/2", 1030, 200, YEL if photo else RED, at=0.8)
    s.render(out)


def S_bars(d, dur, out, T, work):
    s = Scene(1080, 1920, dur, T, work)
    s.text("指定席の倍率（低い順）", "(w-text_w)/2", 220, 70, GREEN)
    rows = d["rows"]
    top = max(v for _, v in rows)
    for j, (name, v) in enumerate(rows):
        y = 360 + j * 120
        at = 0.2 + 0.28 * j
        w = max(int(560 * v / top), 10)
        s.text(name, 70, y, 40, INK, at=at, maxw=900)
        s.rect("0x9DB8A8", w, 40, 70, y + 56, at=at)
        s.text(f"{n1(v)}倍", 70 + w + 20, y + 50, 46, INK, at=at + 0.3)
    y = 360 + len(rows) * 120
    s.text("ボックスシート ？？？", 70, y + 10, 60, RED, at=0.2 + 0.28 * len(rows))
    s.render(out)


def S_box(d, dur, out, T, work):
    s = Scene(1080, 1920, dur, T, work)
    s.text("一番取れない席", "(w-text_w)/2", 400, 80, INK)
    s.text(" ボックスシート ", "(w-text_w)/2", 540, 84, WHITE, box=GREEN, at=0.2)
    s.text(n1(d["box"]), "(w-text_w)/2", 760, 280, RED, at=0.6)
    s.text("倍", "(w-text_w)/2", 1060, 140, RED, at=0.6)
    s.text(f"前日のホープフルSは{n1(d['hopeful']['ボックスシート'])}倍", "(w-text_w)/2", 1320, 54, INK, at=1.4, maxw=960)
    s.render(out)


def S_end(d, dur, out, T, work):
    s = Scene(1080, 1920, dur, T, work)
    s.text("一番取れない席", "(w-text_w)/2", 560, 70, INK)
    s.text(f"ボックスシート {n1(d['box'])}倍", "(w-text_w)/2", 670, 90, RED, maxw=980)
    s.text("全部の席の倍率と", "(w-text_w)/2", 1000, 70, INK, at=0.6)
    s.text("前の日との比べは", "(w-text_w)/2", 1100, 70, INK, at=0.6)
    s.text("横長の本編で", "(w-text_w)/2", 1240, 96, GREEN, at=1.0)
    s.text("出典：JRA 抽選発売申込状況", "(w-text_w)/2", 1700, 36, SUB)
    s.render(out)


# ---------------------------------------------------------------- 台本
def plan_long(d, up_info):
    rows = d["rows"]
    up, nk = up_info
    hist = d["hist"]
    p = [("title", L_title,
          "有馬記念の日の、中山競馬場の指定席。JRAが発表している抽選の倍率を、席の種類ごとに全部並べました。"
          "一番取れない席は、いったい何倍なのか。去年や、前の日のレースとも比べます。", 7.0),
         ("bars", L_bars,
          f"まずは倍率の低い順です。一番入りやすい{rows[0][0]}でも{say_num(rows[0][1])}。"
          f"{rows[1][0]}が{say_num(rows[1][1])}、G-Seatが{say_num(d['now']['G-Seat'])}、"
          f"A-Seatが{say_num(d['now']['A-Seat'])}、B-Seatが{say_num(d['now']['B-Seat'])}。"
          f"そして{rows[-1][0]}が{say_num(rows[-1][1])}。では、一番取れない席は。", 0.4 + 0.55 * (len(rows) + 1) + 2.5),
         ("box", L_box,
          f"ボックスシート、{say_num(d['box'])}です。2番目に高い席の、およそ{d['box'] / rows[-1][1]:.0f}倍。"
          "単純に計算すると、500回申し込んで、やっと1回当たるかどうかという数字です。", 7.0),
         ("hopeful", L_hopeful,
          f"前の日のホープフルステークスと比べてみます。ボックスシートは、ホープフルステークスの日が{say_num(d['hopeful']['ボックスシート'])}。"
          f"有馬記念の日は、同じ席でも、およそ{d['box'] / d['hopeful']['ボックスシート']:.1f}倍取りにくくなります。", 6.5)]
    parts = []
    for y, v in hist.items():
        lead = "そして、" if y == 2026 else ("去年、" if y == 2025 else f"{y}年、")
        parts.append(f"{lead}{v['say']}は、{say_num(v['box'])}。")
    p.append(("years", L_years,
              "では、どんな馬が出た年に、ボックスシートが何倍だったのか、さかのぼってみます。" + "".join(parts)
              + f"{min(hist)}年と比べると、およそ{d['box'] / hist[min(hist)]['box']:.0f}倍になりました。",
              0.5 + 2.2 * len(hist) + 3.0))
    hy = list(hist)
    sk = [k for k in hist[hy[-1]]["seats"] if k != "ボックスシート"]
    best_now = [k for k in sk if max(hist[y]["seats"][k] for y in hy) == hist[2026]["seats"][k]]
    not_now = [k for k in sk if k not in best_now]
    lo = {k: min(hy, key=lambda y: hist[y]["seats"][k]) for k in sk}
    t = "ボックスシート以外の席も、年ごとに並べてみます。"
    for k in ("G-Seat", "B-Seat"):
        t += f"{k}は、{lo[k]}年の{say_num(hist[lo[k]]['seats'][k])}から、今年は{say_num(hist[2026]['seats'][k])}。"
    t += f"{len(sk)}種類のうち{len(best_now)}種類で、今年が6年でいちばん高い倍率です。"
    for k in not_now:
        y = max(hy, key=lambda yy: hist[yy]["seats"][k])
        t += f"{k}だけは、{y}年の{say_num(hist[y]['seats'][k])}がいちばん高くなっています。"
        if y == 2021:
            t += "2021年は、A-Seatの席の数が508席と、翌年の半分ほどしかなかった年です。"
    p.append(("seat_years", L_seat_years, t, 0.4 + 0.5 * 6 + 3.0))
    if d["senko"]:
        sk = d["senko"]
        ys = list(sk)
        t = (f"JRAカード会員が先に申し込める、先行抽選の倍率も見てみます。今年の先行抽選は、G-Seatが{say_num(sk[2026]['G-Seat'])}、"
             f"ボックスシートが{say_num(sk[2026]['ボックスシート'])}。一般抽選になると、G-Seatは{say_num(hist[2026]['seats']['G-Seat'])}、"
             f"ボックスシートは{say_num(d['box'])}まで上がります。先行抽選のボックスシートも、"
             + "、".join(f"{y}年は{say_num(sk[y]['ボックスシート'])}" for y in ys[:-1])
             + f"で、今年は{say_num(sk[2026]['ボックスシート'])}でした。")
        p.append(("senko", L_senko, t, 2.9 + 0.6 * len(ys) + 3.0))
    p.append(("prev", L_prev,
              f"去年の有馬記念と、同じ席どうしで比べると、{nk}種類のうち{up}種類で倍率が上がっています。"
              f"ボックスシートは、去年の{say_num(d['prev']['ボックスシート'])}から、今年は{say_num(d['box'])}になりました。", 6.5))
    p.append(("summary", L_summary,
              f"まとめです。有馬記念の指定席で一番取れないのは、ボックスシートの{say_num(d['box'])}。"
              f"一番入りやすい席でも{say_num(rows[0][1])}でした。数字はJRAの抽選発売申込状況からです。", 7.0))
    return p


def plan_short(d):
    return [("title", S_title, "有馬記念の指定席。一番取れない席は、何倍？", 3.0),
            ("bars", S_bars,
             f"一番入りやすい席でも{say_num(d['rows'][0][1])}。B-Seatは{say_num(d['now']['B-Seat'])}。"
             f"{d['rows'][-1][0]}は{say_num(d['rows'][-1][1])}。", 0.2 + 0.28 * (len(d["rows"]) + 1) + 1.5),
            ("box", S_box,
             f"一番取れないのは、ボックスシート、{say_num(d['box'])}。前の日のホープフルステークスは{say_num(d['hopeful']['ボックスシート'])}でした。", 4.5),
            ("years", S_years,
             "".join(f"{y}年、{v['key']}は{say_num(v['box'])}。" if y != 2026 else
                     f"そして今年が{say_num(v['box'])}。" for y, v in d["hist"].items()),
             0.3 + 1.6 * len(d["hist"]) + 1.5),
            ("end", S_end,
             "全部の席の倍率と、前の日のレースとの比べは、横長の本編で。", 3.5)]


# ---------------------------------------------------------------- 組み立て（race_trend_video.build と同じ流れ）
def build(d, plan, size, name, work, speak, T, photo, extra=None):
    lead, tail = (0.3, 0.4) if name == "short" else (0.5, 0.8)
    timed = []
    for k, (kind, fn, text, minimum) in enumerate(plan):
        v, vd = speak(text.replace("Seat", "シート").replace("ホープフルS", "ホープフルステークス"), f"{name}_{k:02d}")
        dur = max(vd + lead + tail, minimum)
        timed.append((kind, fn, v, dur, text))
        print(f"  {name} 場面{k:02d} {kind:<8}{dur:5.1f}秒  {text[:50]}")
    segs = []
    for k, (kind, fn, _v, dur, _t) in enumerate(timed):
        out = work / f"{name}_{k:02d}.mp4"
        if fn in (L_title, S_title):
            fn(d, dur, out, T, work, photo)
        else:
            fn(d, dur, out, T, work)
        segs.append(out)
    lst = work / f"{name}_concat.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in segs), encoding="utf-8")
    silent = work / f"{name}_silent.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(silent)])
    starts, t = [], 0.0
    for x in timed:
        starts.append(t)
        t += x[3]
    total = t
    import sim_bgm as sb
    i_rev = next(k for k, x in enumerate(timed) if x[0] == "box")
    bgm = sb.make_bgm([("calm", starts[i_rev]), ("fanfare", 3.5), ("result", total - starts[i_rev] - 3.5)],
                      work / f"{name}_bgm.m4a")
    inputs = ["-i", str(silent), "-i", str(bgm)]
    chains, labels = [], []
    for j, (k, x) in enumerate([(k, x) for k, x in enumerate(timed) if x[2]]):
        inputs += ["-i", str(x[2])]
        ms = int((starts[k] + lead) * 1000)
        chains.append(f"[{j + 2}:a]adelay={ms}|{ms},apad=whole_dur={total:.2f}[n{j}]")
        labels.append(f"[n{j}]")
    if labels:
        chains.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0[nar]")
        chains.append("[1:a]volume=0.22[bgm]")
        chains.append("[nar][bgm]amix=inputs=2:normalize=0,loudnorm=I=-15:TP=-1.5:LRA=11[aout]")
    else:
        chains.append("[1:a]volume=0.3[aout]")
    script = work / f"{name}_mix.txt"
    script.write_text(";".join(chains), encoding="utf-8")
    final = SIM / f"{PRE}_{name}.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex_script", str(script), "-map", "0:v",
         "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.2f}", str(final)])
    print(f"保存: {final}（{total:.1f}秒）")
    for k, x in enumerate(timed):
        run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{starts[k] + min(x[3] - 0.3, 3.5):.2f}", "-i", str(final),
             "-vframes", "1", "-q:v", "3", str(SIM / f"{PRE}_{name}_frame_{k:02d}_{x[0]}.jpg")])
    return timed


def thumb(d, size, photo, out, T, work):
    """左上に小さい赤タグ、黄色の帯に2行（黒＝何の話、赤＝答えを伏せた一言）。背景は中山競馬場の写真"""
    w, h = size
    s = Scene(w, h, 1.0, T, work)
    if photo:
        s.photo(photo[0], w, h, 0, 0, photo[1].get("thumb_x", photo[1].get("x", 0.5)),
                photo[1].get("thumb_y", photo[1].get("y", 0.5)))

    def big(txt, x, y, size, color=WHITE, stroke=12, maxw=None):
        if maxw:
            size = fit(txt, maxw, size)
        s.texts.append(T(txt, x, y, size, color) + f":borderw={stroke}:bordercolor=black"
                       f":shadowx={stroke // 2}:shadowy={stroke // 2}:shadowcolor=black@0.6")

    if w > h:
        s.texts.append(T(" 衝撃 ", "w-text_w-80", 60, 170, WHITE, box="0xD7261E"))
        big("有馬記念2026", 60, 60, 120)
        big("指定席の抽選倍率", 60, 220, 120, maxw=1100)
        big(teaser(d) + " → 今年は？", 60, 460, 76, YEL, stroke=10, maxw=1700)
        s.rect(YEL, 1920, 360, 0, 640)
        s.texts.append(T("一番取れない席は", 70, 668, fit("一番取れない席は", 1400, 120), INK))
        s.texts.append(T("何倍？", 70, 800, 170, "0xD7261E"))
        big("？", 1500, 560, 400, YEL, stroke=18)
    else:
        s.texts.append(T(" 衝撃 ", "(w-text_w)/2", 110, 150, WHITE, box="0xD7261E"))
        big("有馬記念2026", "(w-text_w)/2", 380, 120, maxw=980)
        big("指定席の抽選倍率", "(w-text_w)/2", 530, 120, maxw=980)
        big(teaser(d), "(w-text_w)/2", 900, 76, YEL, stroke=10, maxw=980)
        big("今年は…", "(w-text_w)/2", 1010, 76, YEL, stroke=10, maxw=980)
        s.rect(YEL, 1080, 520, 0, 1220)
        s.texts.append(T("一番取れない席は", "(w-text_w)/2", 1260, fit("一番取れない席は", 980, 120), INK))
        s.texts.append(T("何倍？", "(w-text_w)/2", 1420, 250, "0xD7261E"))
    vid = work / f"thumb_{w}.mp4"
    s.render(vid)
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.5", "-i", str(vid), "-vframes", "1", "-q:v", "2", str(out)])
    print(f"保存: {out}")


def fetch_photo(ph, work):
    if not ph:
        return None
    import sim_thumbnail as st
    t = ph["file"] if ph["file"].startswith("File:") else "File:" + ph["file"]
    info = st.file_infos([t])
    if not info:
        print(f"[警告] 写真が使えない（ライセンス外か削除）: {t}")
        return None
    p = work / "photo_bg.jpg"
    return (p, ph, info[0]) if st.download(info[0]["url"], p) else None


def meta(d, photo):
    seats = "\n".join(f"{k}：{n1(v)}倍" for k, v in sorted(d["now"].items(), key=lambda x: -x[1]))
    desc = ("有馬記念2026（12月27日・中山競馬場）の指定席の抽選倍率を、席の種類ごとに並べました。\n\n"
            f"【有馬記念2026 指定席の倍率（一般抽選）】\n{seats}\n"
            f"スマートシート（いちばん低い席）：{d['smart_low'][0]} {n1(d['smart_low'][1])}倍\n\n"
            f"前日のホープフルSのボックスシート：{n1(d['hopeful']['ボックスシート'])}倍\n"
            f"去年（2025年）の有馬記念のボックスシート：{n1(d['prev']['ボックスシート'])}倍\n"
            "※倍率はJRAが発表した一般抽選の応募状況（申込締切は12月17日）。\n\n"
            "出典：JRA「指定席・入場券ネット予約 抽選発売申込状況」https://www.jra.go.jp/ticket/seat/status/2026nakayama.html\n"
            )
    yl = "\n".join(f"{y}年：{n1(v['box'])}倍（{'主な登録馬' if y == 2026 else '主な出走馬'} {'・'.join(v['horses'])}）"
                    for y, v in d["hist"].items())
    desc += (f"\n【有馬記念 ボックスシートの倍率の移り変わり】\n{yl}\n"
             "※2021・2022年は Internet Archive（web.archive.org）に保存された JRA のページ、2023・2024年は netkeiba の記事に載った JRA 発表の一般抽選の倍率\n"
             "https://news.netkeiba.com/?pid=news_view&no=250678\nhttps://news.netkeiba.com/?pid=news_view&no=283747\n")
    if d["senko"]:
        sl = "\n".join(f"{y}年：ボックスシート {n1(v['ボックスシート'])}倍・G-Seat {n1(v['G-Seat'])}倍" for y, v in d["senko"].items())
        desc += (f"\n【先行抽選（JRAカード会員）の倍率】\n{sl}\n"
                 "※先行抽選は土曜更新の途中経過（Internet Archive に保存された JRA のページ）。2022・2024・2025年は確かな数字が見つからないため省略\n")
    if photo:
        c = photo[2]
        desc += (f"\n写真出典（Wikimedia Commons）※切り抜き・文字入れなどの加工をしています\n"
                 f"\"{c['title'].removeprefix('File:')}\" by {c['author']}, {c['license']} {c['license_url']}\n")
    desc += "\n#有馬記念 #競馬 #中山競馬場 #指定席"
    return {
        "title": f"有馬記念の指定席、{teaser(d)}…今年一番取れない席は何倍？",
        "short_title": "有馬記念の指定席、今年一番取れない席は何倍？ #shorts",
        "description": desc,
        "answer_in_video": f"ボックスシート {n1(d['box'])}倍",
    }


def main() -> None:
    no_voice = "--no-voice" in sys.argv
    d = load()
    work = SIM / f"work_{PRE}"
    work.mkdir(parents=True, exist_ok=True)
    T = Text(work, find_font())
    photo = None if no_voice else fetch_photo(d["photo"], work)
    # 去年との比較の数（台本で使う）を先に数える
    keys = [k for k in d["prev"] if k in d["now"] or k == "K-Seat"]
    up = sum(d["now"][k if k in d["now"] else "K-Seat（キングシート）"] > d["prev"][k] for k in keys)
    pl, ps = plan_long(d, (up, len(keys))), plan_short(d)
    for plan in (pl, ps):
        said = "".join(x[2] for x in plan if x[0] == "box")
        if say_num(d["box"]) not in said:
            raise SystemExit("答え（ボックスシートの倍率）が動画で発表されていない")
    build(d, pl, (1920, 1080), "long", work, speaker(work, no_voice), T, photo)
    build(d, ps, (1080, 1920), "short", work, speaker(work, no_voice, "+22%"), T, photo)
    thumb(d, (1920, 1080), photo, SIM / f"{PRE}_thumb.jpg", T, work)
    thumb(d, (1080, 1920), photo, SIM / f"{PRE}_short_thumb.jpg", T, work)
    m = meta(d, photo)
    for t in (m["title"], m["short_title"], m["description"]):
        if "人気" in t:
            raise SystemExit("タイトル・概要欄に使わない言葉が入っている")
    (SIM / f"{PRE}_meta.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(m, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
