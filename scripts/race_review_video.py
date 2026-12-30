#!/usr/bin/env python3
"""G1 の振り返り動画（横 1920×1080・ショート 1080×1920）とサムネを、台本の JSON だけから作る。投稿はしない。

入力: data/story/<レース>_review.json
  long / short: 場面の並び {key, photo, head, pages:[{type, say, ...}]}。1画面に1つだけ見せ、読み上げに合わせてめくる
  page の type: big（label, lines, sub）/ corner（label, vals=[[見出し, 値], ...]）/ quote（lines, who, src）/ rows（label, rows=[[左, 中, 右], ...]）
使い方: python scripts/race_review_video.py data/story/arima_review.json [--no-voice] [--jobs long,short]
「人気」は使わない（build が止める）。言葉の引用は記事のまま。Pillow / numpy / drawbox は使わない。
"""
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import lovcen_arima_video as lav  # noqa: E402
from allhorse_video import credit  # noqa: E402
from cine import ACC, RED, SUB, WHITE, Cine, F, text_width  # noqa: E402
from lovcen_arima_video import DARK, ORANGE  # noqa: E402
from race_trend_video import Scene, speaker  # noqa: E402
from seat_odds_video import YEL  # noqa: E402
from sire_ranking_video import Text, fit, run  # noqa: E402
from yutaka_arima_video import fetch_photos  # noqa: E402

SIM = Path("sim")
CX = "(w-text_w)/2"
SAFE = 850      # ショートの文字の幅。右端 160px は高評価・コメントなどのボタンが重なるので空ける


def title(d, dur, out, T, work, P, size, sc):
    wide = size[0] > size[1]
    c = Cine(*size, dur, work, out.stem)
    ph = P.get(sc["photo"])
    if ph:
        c.bg(ph[0], ph[1].get("x", 0.5), ph[1].get("y", 0.5), "sharp", 0.16)
    c.gradient(0.2 if wide else 0.35, 0.93)
    x, y, big = (96, 560, 150) if wide else (70, 1000, 130)
    c.text(sc["head"], x + 4, y, 50, ACC, "bold", 0.1, maxw=size[0] - 2 * x)
    c.bar(ACC, 140, 4, x + 4, y + 72, 0.2)
    for k, ln in enumerate(sc["lines"]):
        c.text(ln, x, y + 104 + int(big * 1.22) * k, big, WHITE, "black", 0.3 + 0.2 * k, maxw=size[0] - 2 * x if wide else SAFE, rise=40)
    credit(c, ph, x + 4, 1036 if wide else 1600)
    c.render(out)


def scene(d, dur, out, T, work, P, size, sc, weights):
    wide = size[0] > size[1]
    c = Cine(*size, dur, work, out.stem)
    ph = P.get(sc.get("photo"))
    back = P.get(sc.get("bg")) or P.get("bg")
    if wide:
        if ph or not back or not d.get("sharp_bg"):
            c.bg(ph[0] if ph else back[0] if back else None, mode="blur", dim=0.6 if ph else 0.36)
        else:      # 写真の無い場面は、背景の写真を暗くして見せる
            c.bg(back[0], back[1].get("x", 0.5), back[1].get("y", 0.5), "sharp", 0.24)
            c.gradient(0.1, 0.95, left=True)
            credit(c, back, 110, 1040)
        x, w, top, bot = (830, 1040, 210, 1000) if ph else (110, 1700, 190, 1020)
        if ph:
            c.photo_card(ph[0], 0, 0, 760, 1080, ph[1].get("x", 0.5), ph[1].get("y", 0.5), 0.0)
            c.bar(ACC, 6, 1080, 760, 0, 0.0, grow=False)
            credit(c, ph, 40, 1040)
        c.text(sc["head"], x, 84, 50, ACC, "bold", 0.1, maxw=w)
        c.bar(ACC, 140, 4, x, 160, 0.2)
    else:
        x, w = 70, SAFE
        if ph:
            c.bg(ph[0], ph[1].get("x", 0.5), ph[1].get("y", 0.5), "sharp", 0.1)
            c.gradient(0.34, 0.97)
            top, bot = 960, 1560
            credit(c, ph, x, 1600)
        else:
            if back and d.get("sharp_bg"):
                c.bg(back[0], back[1].get("x", 0.5), back[1].get("y", 0.5), "sharp", 0.3)
                c.gradient(0.0, 0.75)
                credit(c, back, x, 1600)
                top, bot = 760, 1560
            else:
                c.bg(back[0] if back else None, mode="blur", dim=0.36)
                top, bot = 560, 1560
        c.text(sc["head"], x, top - 110, 50, ACC, "bold", None, maxw=w)
        c.bar(ACC, 140, 4, x, top - 34, 0.1)
    total, t = sum(weights), 0.35
    for k, (pg, n) in enumerate(zip(sc["pages"], weights)):
        at = t
        t += (dur - 1.0) * n / total
        c.until = t - 0.05 if k < len(weights) - 1 else None
        kind = pg["type"]
        if kind == "big":
            fs = pg.get("size", 124 if wide else 112 if ph else 136)
            lh = int(fs * 1.25)
            y = top + 40 + (0 if not wide else max(0, (bot - top - lh * len(pg["lines"]) - 260) // 3))
            if pg.get("label"):
                c.text(pg["label"], x + 4, y, 48, SUB, "bold", at, maxw=w)
                y += 90
            for j, ln in enumerate(pg["lines"]):
                hot = ln.startswith("*")
                c.text(ln.lstrip("*"), x, y + lh * j, fs, ACC if hot else WHITE, "black", at + 0.15 + 0.15 * j, maxw=w)
            y += lh * len(pg["lines"]) + 24
            for j, ln in enumerate(pg.get("sub", [])):
                c.text(ln, x + 4, y + 62 * j, 42, SUB, "bold", at + 0.5 + 0.1 * j, maxw=w)
        elif kind == "corner":
            y = top + (150 if wide else 60)
            c.text(pg["label"], x + 4, y, 46, SUB, "bold", at, maxw=w)
            m = len(pg["vals"])
            step = w // m
            for j, (h, v) in enumerate(pg["vals"]):
                a = at + 0.3 + 0.35 * j
                last = j == m - 1
                c.text(h, x + step * j + 4, y + 110, 34, SUB, "bold", a)
                c.text(v, x + step * j, y + 160, (150 if not ph else 124) if wide else 120, ACC if last else WHITE, "black", a, maxw=step - 44)
            for j, ln in enumerate(pg.get("sub", [])):
                c.text(ln, x + 4, y + 390 + 62 * j, 44, WHITE, "bold", at + 0.6 + 0.35 * m, maxw=w)
        elif kind == "quote":
            fs, lh = (60, 96) if wide else (54, 84)
            lines = ("「" + pg["lines"] + "」").split("|")
            y = top + (max(20, (bot - top - lh * len(lines) - 180) // 2) if wide else 30)
            for j, ln in enumerate(lines):
                c.text(ln, x, y + lh * j, fs, WHITE, "serif", at + 0.12 * j, maxw=w)
            c.text(pg["who"], x + 4, y + lh * len(lines) + 34, 44, ACC, "bold", at + 0.4, maxw=w)
            c.text(pg["src"], x + 4, y + lh * len(lines) + 96, 26, SUB, "bold", at + 0.5, maxw=w, shadow=False)
        elif kind == "rows":
            y = top + (20 if wide else 20)
            if pg.get("label"):
                c.text(pg["label"], x + 4, y, 50, SUB, "bold", at, maxw=w)
                y += 100
            m = len(pg["rows"])
            step = min(150 if wide else 160, (bot - y) // m)
            fs = min(84, int(step * 0.62))
            wid = [max(text_width(r[i].lstrip("*"), z) for r in pg["rows"]) for i, z in ((0, fs), (1, fs), (2, int(fs * 0.72)))]
            c1 = int(min(wid[0] + 50, w * (0.34 if wide else 0.4)))      # 列の幅は中身に合わせる（馬名を小さくしない）
            c3 = int(min(wid[2] + 10, w * 0.3)) if wid[2] else 0
            gap = min(w - c3, c1 + wid[1] + 90)
            for j, (a, b, e) in enumerate(pg["rows"]):
                tt = at + 0.3 + (0.25 if len(pg["rows"]) > 3 else 0.5) * j
                hot = a.startswith("*")
                c.text(a.lstrip("*"), x, y + step * j, fs, ACC if hot else SUB, "black", tt, maxw=c1 - 20)
                c.text(b, x + c1, y + step * j, fs, ACC if hot else WHITE, "black", tt + 0.05, maxw=w - c1 - c3 - 20)
                c.text(e, x + int(gap), y + step * j + int(fs * 0.2), int(fs * 0.72), ACC if hot else SUB, "bold", tt + 0.1, maxw=c3)
    c.render(out)


def plan(d, which):
    p = []
    for sc in d[which]:
        kind = "answer" if sc.get("answer") else sc["key"]
        if "lines" in sc:
            p.append((kind, title, (sc,), sc["say"], sc.get("min", 4)))
        else:
            says = [pg["say"] for pg in sc["pages"]]
            p.append((kind, scene, (sc, [max(len(x), 4) for x in says]), "".join(says), sc.get("min", 4)))
    return p


def thumb(d, P, size, out, work):
    w, h = size
    T = Text(work, F("black"))
    s = Scene(w, h, 1.0, T, work)
    th = d["thumb" if w > h else "s_thumb"]

    def big(txt, x, y, sz, color=WHITE, stroke=18, maxw=None):
        s.texts.append(T(txt, x, y, fit(txt, maxw, sz) if maxw else sz, color)
                       + f":borderw={stroke}:bordercolor=black:shadowx=8:shadowy=8:shadowcolor=black@0.6")
    ph = P.get("thumb")
    s.rect(DARK, w, h, 0, 0)
    if w > h:
        if ph:
            s.photo(ph[0], 960, 1080, 960, 0, ph[1].get("x", 0.5), ph[1].get("y", 0.4))
        s.texts.append(T(th["tag"], 60, 50, 60, WHITE, box="0xD7261E"))
        for ln, y, sz, col in zip(th["lines"], (190, 470, 760), (250, 250, 270), (WHITE, YEL, ORANGE)):
            big(ln, 50, y, sz, col, maxw=th.get("maxw", 1150))
    else:
        if ph:
            s.photo(ph[0], 1080, 960, 0, 0, ph[1].get("x", 0.5), ph[1].get("y", 0.4))
        s.texts.append(T(th["tag"], CX, 780, 68, WHITE, box="0xD7261E"))
        for ln, y, sz, col in zip(th["lines"], (920, 1170, 1410), (220, 220, 240), (WHITE, YEL, ORANGE)):
            big(ln, CX, y, sz, col, maxw=1010)
    vid = work / f"thumb_{w}.mp4"
    s.render(vid)
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.5", "-i", str(vid), "-vframes", "1", "-q:v", "2", str(out)])


def main():
    d = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    shown = json.dumps([d["long"], d["short"], d["thumb"], d["s_thumb"]], ensure_ascii=False)
    if "人気" in shown:
        sys.exit("使わない言葉が台本にある")
    no_voice = "--no-voice" in sys.argv
    jobs = sys.argv[sys.argv.index("--jobs") + 1].split(",") if "--jobs" in sys.argv else ["long", "short"]
    work = SIM / f"work_{d['prefix']}"
    work.mkdir(parents=True, exist_ok=True)
    T = Text(work, F("bold"))
    if os.environ.get("LOCAL_PHOTO"):
        fake = {"author": "test", "license": "test", "title": "test", "license_url": ""}
        P = {k: (Path(os.environ["LOCAL_PHOTO"]), v, fake) for k, v in d["photos"].items()}
    else:
        P = fetch_photos(d, work)
    if miss := set(d["photos"]) - set(P):
        sys.exit(f"写真が取れない: {miss}")
    fix = sorted(d.get("say_fix", {}).items(), key=lambda x: -len(x[0]))

    def say(f):
        def g(text, key):
            for a, b in fix:
                text = text.replace(a, b)
            return f(text, key)
        return g
    bgm = None if no_voice else d.get("bgm", "bgm_orchestra12")
    for k, size, rate in (("long", (1920, 1080), "+6%"), ("short", (1080, 1920), "+20%")):
        if k in jobs:
            lav.build(d, plan(d, k), k, size, work, say(speaker(work, no_voice, rate)), T, P, free_bgm=bgm)
    thumb(d, P, (1920, 1080), SIM / f"{d['prefix']}_thumb.jpg", work)
    thumb(d, P, (1080, 1920), SIM / f"{d['prefix']}_short_thumb.jpg", work)
    seen = {}
    for c in P.values():
        i = c[2]
        seen[i["title"]] = f"\"{i['title'].removeprefix('File:')}\" by {i['author']}, {i['license']} {i['license_url']}"
    src = sorted({pg["src"] for s in d["long"] + d["short"] for pg in s.get("pages", []) if pg["type"] == "quote"})
    (SIM / f"{d['prefix']}_meta.json").write_text(json.dumps({"credits": list(seen.values()), "sources": src}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
