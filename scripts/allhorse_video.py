#!/usr/bin/env python3
"""G1 全頭診断の動画（横 1920×1080・ショート 1080×1920）とサムネを作る。投稿はしない。

入力: data/story/<レース>_allhorse.json（強み・不安の文と写真）、data/allhorse/<レース>_data.json（JRAの全成績）、
      data/allhorse/<レース>_comments.json（陣営の言葉。記事のまま）、data/story/arima_final.json（過去10年の条件）
使い方: python scripts/allhorse_video.py data/story/arima_allhorse.json [--no-voice] [--only 1,3,16]
「人気」は使わない。Pillow / numpy / drawbox は使わない。
"""
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import lovcen_arima_video as lav  # noqa: E402
from cine import ACC, RED, SUB, WHITE, Cine, F  # noqa: E402
from lovcen_arima_video import DARK, ORANGE  # noqa: E402
from race_trend_video import Scene, speaker  # noqa: E402
from seat_odds_video import YEL  # noqa: E402
from sire_ranking_video import Text, fit, run  # noqa: E402
from waku_final_short import WAKU, WAKU_FG  # noqa: E402
from yutaka_arima_video import fetch_photos  # noqa: E402

SIM = Path("sim")
CX = "(w-text_w)/2"
GOOD = "0x4CC38A"
CK = [("前走GI", "prev_g1"), ("前走5着以内", "prev_top5"), ("近5走で重賞勝ち", "graded_win5"), ("3〜5歳", "age"), ("1〜6枠", "waku")]


def checks(h) -> list[bool]:
    p = h["past4"][0]
    rows = [(r["date"], r["pos"], r["grade"]) for r in h["last"]] + \
           [(r["date"], int(re.sub(r"\D", "", r["place"]) or 99), r["grade"].replace("I", "1", 1) if r["grade"] == "GI" else r["grade"]) for r in h["outside"]]
    last5 = sorted(rows, reverse=True)[:5]
    return [p["grade"] == "GI", int(re.sub(r"\D", "", p["place"]) or 99) <= 5,
            any(x[1] == 1 and x[2] in ("G1", "G2", "G3", "GII", "GIII") for x in last5), 3 <= h["age"] <= 5, h["waku"] <= 6]


def wrap(s: str, n: int) -> list[str]:
    """日本語の自動改行（、。のあとを優先。行頭に句読点・閉じかっこを置かない）"""
    out, cur = [], ""
    for ch in s:
        cur += ch
        if len(cur) >= n:
            cut = max(cur.rfind("、"), cur.rfind("。")) + 1
            if cut < n * 0.6:
                cut = len(cur)
            out.append(cur[:cut])
            cur = cur[cut:]
    if cur:
        if out and all(c in "、。」）)ー々ょゃゅっ" for c in cur):
            out[-1] += cur
        else:
            out.append(cur)
    for i in range(1, len(out)):
        while out[i] and out[i][0] in "、。」）)ーょゃゅっ々":
            out[i - 1] += out[i][0]
            out[i] = out[i][1:]
    return [x for x in out if x]


def credit(c, ph, x, y):
    if ph:
        r = ph[2]
        c.text(f"Photo: {r['author'][:36]} / {r['license']}（Wikimedia Commons）", x, y, 18, SUB, "bold", None, shadow=False)


def waku_tag(c, h, x, y, size, at):
    w = h["waku"] - 1
    c.text(f" {h['waku']}枠{h['umaban']}番 ", x, y, size, WAKU_FG[w], "black", at, box=WAKU[w], shadow=False)


def wr(d, h) -> str:
    return "－".join(map(str, d["wrec"]["waku"][str(h["waku"])]))


def wr_say(d, w: int) -> str:
    a = d["wrec"]["waku"][str(w)]
    hit = "、".join(f"{k}着{n}回" for k, n in zip((1, 2, 3), a) if n)
    return f"{w}枠は過去{d['wrec']['n_years']}年で、" + ("" if a[0] else "勝ちがなく、") + hit + "。"


# ---------------------------------------------------------------- 横
def l_waku(d, dur, out, T, work, P, size):
    """枠ごとの成績の一覧"""
    c = Cine(*size, dur, work, out.stem)
    ph = P.get("title")
    c.bg(ph[0] if ph else None, mode="blur", dim=0.6)
    r = d["wrec"]
    c.text(f"{d['race_name']} 枠ごとの成績", 100, 56, 60, WHITE, "serif", 0.0)
    c.text(f"{r['from']}〜{r['to']}年の{r['n_years']}回", 800, 76, 36, SUB, "bold", 0.1)
    c.bar(ACC, 140, 4, 100, 146, 0.2)
    for x, t in ((480, "1着"), (680, "2着"), (880, "3着"), (1080, "着外"), (1360, "3着以内に入った割合")):
        c.text(t, x, 172, 32, SUB, "bold", 0.2)
    best = max(v[0] for v in r["waku"].values())
    for k in range(8):
        v, y, at = r["waku"][str(k + 1)], 226 + 102 * k, 0.4 + 0.15 * k
        rate = sum(v[:3]) / sum(v)
        c.text(f" {k + 1}枠 ", 130, y + 14, 46, WAKU_FG[k], "black", at, box=WAKU[k], shadow=False)
        for j, (x, n) in enumerate(zip((480, 680, 880, 1080), v)):
            col = RED if j == 0 and n == 0 else ACC if j == 0 and n == best else WHITE if j < 3 else SUB
            c.text(str(n), x, y, 66, col, "black", at + 0.05)
        c.bar(ACC if rate == max(sum(q[:3]) / sum(q) for q in r["waku"].values()) else "0x6B665C", int(900 * rate), 40, 1360, y + 22, at + 0.1)
        c.text(f"{rate * 100:.0f}%", 1360 + int(900 * rate) + 20, y + 14, 46, WHITE, "black", at + 0.3)
    c.render(out)


def l_title(d, dur, out, T, work, P, size):
    c = Cine(*size, dur, work, out.stem)
    ph = P.get("title")
    if ph:
        c.bg(ph[0], ph[1].get("x", 0.5), ph[1].get("y", 0.4), "sharp", 0.2)
    c.gradient(0.2, 0.92)
    c.text(f"{d['race_name']}{d['year']}　枠順確定", 100, 520, 48, ACC, "bold", 0.1)
    c.bar(ACC, 140, 4, 100, 590, 0.2)
    c.text("全16頭 診断", 96, 620, 190, WHITE, "black", 0.3, rise=40)
    c.text("強みと不安を、データと陣営の言葉で", 100, 860, 60, WHITE, "serif", 0.8)
    credit(c, ph, 100, 1036)
    c.render(out)


def l_rule(d, dur, out, T, work, P, size):
    c = Cine(*size, dur, work, out.stem)
    ph = P.get("title")
    c.bg(ph[0] if ph else None, mode="blur", dim=0.58)
    c.text("過去10年の勝ち馬が、全員満たしていた5つの条件", 100, 90, 54, WHITE, "serif", 0.0)
    c.bar(ACC, 140, 4, 100, 180, 0.2)
    for k, x in enumerate(d["conds"]):
        y = 240 + 145 * k
        at = 1.2 + (dur - 4.5) * k / 5
        c.text(f"0{k + 1}", 100, y, 64, ACC, "black", at)
        c.text(x["label"].split("（")[0], 230, y - 4, 70, WHITE, "black", at + 0.05)
        c.text(f"当てはまらない馬は {x['uns_n']}頭走って0勝", 1020, y + 14, 42, SUB, "bold", at + 0.2)
    c.render(out)


def l_horse(d, dur, out, T, work, P, size, name, cue):
    h, s = d["H"][name], d["horses"][name]
    c = Cine(*size, dur, work, out.stem)
    ph = P.get(name)
    c.bg(ph[0] if ph else None, mode="blur", dim=0.62)
    PW, X = 760, 830
    w = h["waku"] - 1
    if ph:
        c.photo_card(ph[0], 0, 0, PW, 1080, ph[1].get("x", 0.5), ph[1].get("y", 0.5), 0.0)
    else:       # 自由に使える写真が無い馬は、枠の色と馬番を大きく見せる
        c.bar(WAKU[w], PW, 1080, 0, 0, 0.0, grow=False)
        num = str(h["umaban"])
        c.text(num, f"({PW}-text_w)/2", 270, 420, WAKU_FG[w], "black", 0.1, shadow=False)
    c.bar(ACC, 6, 1080, PW, 0, 0.0, grow=False)
    waku_tag(c, h, X + 14, 70, 44, 0.1)
    c.text(f"{d['race_name']}の{h['waku']}枠　過去{d['wrec']['n_years']}年", X + 290, 56, 28, SUB, "bold", 0.3)
    c.text(wr(d, h), X + 290, 92, 52, ACC, "black", 0.35)
    c.text("1着－2着－3着－着外", X + 640, 112, 26, SUB, "bold", 0.4)
    c.text(name, X, 150, 118, WHITE, "black", 0.2, maxw=1030)
    who = f"{h['sex']}{h['age']}　{h['jockey']}"
    c.text(who + (f"　{h['trainer']}" if h["trainer"] else ""), X, 300, 38, SUB, "bold", 0.35)
    # 近4走
    for k, r in enumerate(h["past4"][:4]):
        x = X + 262 * k
        pos = int(re.sub(r"\D", "", r["place"]) or 0)
        c.bar(ACC if pos == 1 else "0x4A463E", 240, 4, x, 384, 0.5 + 0.12 * k)
        c.text(("前走 " if k == 0 else f"{k + 1}走前 ") + r["race"], x, 398, 26, SUB, "bold", 0.5 + 0.12 * k, maxw=244)
        c.text(r["place"] or "中止", x, 432, 54, ACC if pos == 1 else WHITE, "black", 0.55 + 0.12 * k)
    for k, (lab, key, col) in enumerate((("強み", "good", GOOD), ("不安", "bad", RED))):
        y, at = 540 + 150 * k, cue[key]
        c.text(f" {lab} ", X + 14, y + 26, 38, "0x101010", "black", at, box=col, shadow=False)
        for j, ln in enumerate(s[key].split("|")):
            c.text(ln, X + 160, y - 4 + 68 * j + (0 if "|" in s[key] else 30), 58, WHITE, "black", at + 0.1 + 0.15 * j, maxw=870)
    q = d["quotes"][name]
    c.bar("0x55524B", 1030, 2, X, 846, cue["quote"])
    # 最後の行に「です」」だけ残るような改行を避けて、1行の文字数を選ぶ
    lines = min((wrap("「" + q["quote"] + "」", n) for n in (27, 28, 26, 25, 24, 23)), key=lambda v: (len(v) > 3, len(v[-1]) < 6))
    fs = 36 if len(lines) <= 3 else 30
    if len(lines) > 3:
        lines = wrap("「" + q["quote"] + "」", 33)
    for j, ln in enumerate(lines):
        c.text(ln, X, 862 + (fs + 14) * j, fs, WHITE, "serif", cue["quote"] + 0.1 * j)
    c.text(f"{q['who']}（{q['short']}）", X, 1022, 24, SUB, "bold", cue["quote"] + 0.2, shadow=False)
    # 条件
    ok = checks(h)
    c.bar("black", PW, 210, 0, 870, cue["check"], grow=False, alpha=0.72)
    c.text(f"勝ち馬の条件　{sum(ok)}/5", 40, 884, 50, ACC if all(ok) else WHITE, "black", cue["check"])
    for k, ((lab, _), v) in enumerate(zip(CK, ok)):
        x, y = 40 + 236 * (k % 3), 960 + 46 * (k // 3)
        c.text(("○ " if v else "× ") + lab, x, y, 27, GOOD if v else RED, "black", cue["check"] + 0.1 * k, shadow=False)
    credit(c, ph, 40, 1054)
    c.render(out)


def l_sum(d, dur, out, T, work, P, size):
    c = Cine(*size, dur, work, out.stem)
    ph = P.get("title")
    c.bg(ph[0] if ph else None, mode="blur", dim=0.6)
    c.text("5つの条件、いくつ満たした？", 100, 60, 60, WHITE, "serif", 0.0)
    c.bar(ACC, 140, 4, 100, 150, 0.2)
    order = sorted(d["H"].values(), key=lambda h: (-sum(checks(h)), h["umaban"]))
    for k, h in enumerate(order):
        n = sum(checks(h))
        x, y, at = 100 + 890 * (k // 8), 190 + 104 * (k % 8), 0.3 + 0.08 * k
        w = h["waku"] - 1
        c.text(f"{h['umaban']:>2} ", x + 10, y + 12, 40, WAKU_FG[w], "black", at, box=WAKU[w], shadow=False)
        c.text(h["horse"], x + 100, y, 54, ACC if n == 5 else WHITE, "black", at, maxw=520)
        c.text(f"{n}/5", x + 660, y - 4, 62, ACC if n == 5 else SUB, "black", at)
    c.render(out)


def l_end(d, dur, out, T, work, P, size):
    c = Cine(*size, dur, work, out.stem)
    ph = P.get("end") or P.get("title")
    if ph:
        c.bg(ph[0], ph[1].get("x", 0.5), ph[1].get("y", 0.4), "sharp", 0.25)
    c.gradient(0.2, 0.92)
    c.text(f"{d['race_name']}　{d['when']}", 100, 560, 46, ACC, "bold", 0.1)
    c.text("あなたの本命は、どの馬？", 100, 660, 120, WHITE, "serif", 0.4)
    c.text("過去の成績をまとめたもので、結果を約束するものではありません", 100, 860, 34, SUB, "bold", 0.8)
    credit(c, ph, 100, 1036)
    c.render(out)


# ---------------------------------------------------------------- 縦
def s_title(d, dur, out, T, work, P, size):
    c = Cine(*size, dur, work, out.stem)
    ph = P.get("title")
    if ph:
        c.bg(ph[0], ph[1].get("x", 0.5), ph[1].get("y", 0.5), "sharp", 0.16)
    c.gradient(0.3, 0.94)
    c.text(f"{d['race_name']}{d['year']}　枠順確定", CX, 1010, 56, ACC, "bold", 0.0)
    c.text("全16頭を", CX, 1100, 150, WHITE, "black", 0.1)
    c.text("ひと言で診断", CX, 1290, 140, WHITE, "black", 0.2, maxw=980)
    credit(c, ph, 60, 1600)
    c.render(out)


def s_horse(d, dur, out, T, work, P, size, name):
    h = d["H"][name]
    c = Cine(*size, dur, work, out.stem)
    ph = P.get(name)
    w = h["waku"] - 1
    if ph:
        c.bg(ph[0], ph[1].get("x", 0.5), ph[1].get("y", 0.5), "sharp", 0.08)
        c.gradient(0.4, 0.95)
    else:
        c.bar(WAKU[w], 1080, 900, 0, 0, 0.0, grow=False)
        c.text(str(h["umaban"]), CX, 220, 480, WAKU_FG[w], "black", None, shadow=False)
    waku_tag(c, h, 90, 1000, 58, None)
    c.text(f"{h['waku']}枠の過去{d['wrec']['n_years']}年", 400, 962, 34, WHITE, "bold", 0.05)
    c.text(wr(d, h), 400, 1010, 56, ACC, "black", 0.1)
    c.text(name, 76, 1100, 130, WHITE, "black", 0.05, maxw=930, rise=30)
    c.text(h["jockey"], 80, 1260, 50, SUB, "bold", 0.1)
    c.bar(ACC, 220, 5, 80, 1345, 0.1)
    for j, ln in enumerate(d["horses"][name]["one"].split("|")):
        c.text(ln, 80, 1375 + 100 * j, 78, ACC, "black", 0.25 + 0.1 * j, maxw=930)
    credit(c, ph, 60, 1600)
    c.render(out)


def s_end(d, dur, out, T, work, P, size):
    c = Cine(*size, dur, work, out.stem)
    ph = P.get("title")
    c.bg(ph[0] if ph else None, mode="blur", dim=0.55)
    c.text("あなたの本命は、", CX, 640, 110, WHITE, "serif", 0.0)
    c.text("どの馬？", CX, 790, 190, ACC, "black", 0.2)
    c.text(f"{d['race_name']}　12月27日（日）15時40分", CX, 1080, 46, WHITE, "bold", 0.4)
    c.text("強みと不安・陣営の言葉は、横長の本編で", CX, 1170, 42, SUB, "bold", 0.5, maxw=960)
    c.render(out)


# ---------------------------------------------------------------- 台本
def plan_long(d, only):
    p = [("title", l_title, (), "有馬記念、枠順が確定しました。出走する16頭すべての、強みと不安を、データと陣営の言葉で見ていきます。", 5),
         ("rule", l_rule, (), "その前に、ひとつ物差しを。過去10年の勝ち馬は、全員がこの5つを満たしていました。"
                             "前走がGI。前走5着以内。近5走で重賞勝ち。3歳から5歳。そして、1枠から6枠。各馬がいくつ満たすかも、あわせて見ていきます。", 12)]
    R = d["wrec"]["waku"]
    top = max(R, key=lambda w: (R[w][0], sum(R[w][:3])))
    zero = "と".join(f"{w}枠" for w in R if R[w][0] == 0)
    p.append(("waku", l_waku, (), f"枠ごとの成績はこうです。一番勝っているのは{top}枠の{R[top][0]}勝で、3着以内も{sum(R[top][:3])}回。"
                                  f"逆に、{zero}からは、過去{d['wrec']['n_years']}年で勝ち馬が出ていません。それでは、内枠から順番に見ていきます。", 10))
    seen_w = set()
    for h in sorted(d["H"].values(), key=lambda h: h["umaban"]):
        if only and h["umaban"] not in only:
            continue
        n, s, q = h["horse"], d["horses"][h["horse"]], d["quotes"][h["horse"]]
        k = sum(checks(h))
        miss = [a for (a, _), v in zip(CK, checks(h)) if not v]
        say = q["quote"].replace("(", "").replace(")", "")
        head = f"{h['waku']}枠{h['umaban']}番、{n}。" + ("" if h["waku"] in seen_w else wr_say(d, h["waku"]))   # 枠の成績は同じ枠の1頭目で読む
        seen_w.add(h["waku"])
        parts = [("head", head), ("good", s["good_say"] + "。"), ("bad", s["bad_say"] + "。"),
                 ("quote", f"{q['who_say']}は、「{say}」"), ("check", f"条件は、5つすべてクリアです。" if k == 5 else f"条件は、5つのうち{k}つ。")]
        p.append((f"h{h['umaban']}", l_horse, (n, [(a, len(b)) for a, b in parts]), "".join(b for _, b in parts), 12))
    full = [h["horse"] for h in sorted(d["H"].values(), key=lambda h: h["umaban"]) if sum(checks(h)) == 5]
    p.append(("answer", l_sum, (), f"16頭をまとめると、こうなりました。5つすべてを満たしたのは、{'、'.join(full)}の{len(full)}頭です。", 9))
    p.append(("end", l_end, (), "有馬記念は、12月27日、日曜日。15時40分発走です。あなたの本命は、どの馬ですか。", 6))
    return p


def plan_short(d, only):
    p = [("title", s_title, (), "有馬記念、枠順確定。全16頭を、ひと言で診断。", 2.5)]
    for h in sorted(d["H"].values(), key=lambda h: h["umaban"]):
        if only and h["umaban"] not in only:
            continue
        p.append(("answer" if len(p) == 1 else f"h{h['umaban']}", s_horse, (h["horse"],),
                  f"{h['umaban']}番、{h['horse']}。{d['horses'][h['horse']]['one'].replace('|', '')}。", 2.4))
    p.append(("end", s_end, (), "あなたの本命は、どの馬ですか？", 3.0))
    return p


def cued(fn):
    """読み上げの長さの割合から、強み・不安・コメントを出す時刻を決める"""
    def g(d, dur, out, T, work, P, size, name, parts):
        total, t, cue = sum(n for _, n in parts), 0.4, {}
        for k, n in parts:
            cue[k] = t
            t += (dur - 1.3) * n / total
        fn(d, dur, out, T, work, P, size, name, cue)
    return g


def thumb(d, P, size, out, work):
    w, h = size
    T = Text(work, F("black"))
    s = Scene(w, h, 1.0, T, work)

    def big(txt, x, y, sz, color=WHITE, stroke=16, maxw=None):
        sz = fit(txt, maxw, sz) if maxw else sz
        s.texts.append(T(txt, x, y, sz, color) + f":borderw={stroke}:bordercolor=black:shadowx=8:shadowy=8:shadowcolor=black@0.6")
    ph = P.get("thumb") or P.get("title")
    s.rect(DARK, w, h, 0, 0)
    if w > h:
        if ph:
            s.photo(ph[0], 900, 1080, 1020, 0, ph[1].get("x", 0.5), ph[1].get("y", 0.4))
        s.texts.append(T(" 有馬記念2026 枠順確定 ", 60, 50, 60, WHITE, box="0xD7261E"))
        big("全16頭", 50, 170, 330, YEL, 22, maxw=1180)
        big("強みと", 60, 580, 200)
        big("不安", 60, 800, 240, ORANGE, 20)
    else:
        if ph:
            s.photo(ph[0], 1080, 960, 0, 0, ph[1].get("x", 0.5), ph[1].get("y", 0.4))
        s.texts.append(T(" 有馬記念 枠順確定 ", CX, 90, 72, WHITE, box="0xD7261E"))
        big("全16頭", CX, 900, 290, YEL, 22, maxw=1020)
        big("ひと言で", CX, 1250, 180)
        big("診断", CX, 1450, 260, ORANGE, 20)
    vid = work / f"thumb_{w}.mp4"
    s.render(vid)
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.5", "-i", str(vid), "-vframes", "1", "-q:v", "2", str(out)])


def main():
    d = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    no_voice = "--no-voice" in sys.argv
    only = [int(x) for x in sys.argv[sys.argv.index("--only") + 1].split(",")] if "--only" in sys.argv else []
    d["H"] = {h["horse"]: h for h in json.loads(Path(d.get("data", "data/allhorse/arima2026_data.json")).read_text(encoding="utf-8"))}
    d["quotes"] = json.loads(Path(d.get("comments", "data/allhorse/arima2026_comments.json")).read_text(encoding="utf-8"))["comments"]
    d["conds"] = json.loads(Path("data/story/arima_final.json").read_text(encoding="utf-8"))["conditions"]
    d["wrec"] = json.loads(Path(d.get("waku_record", "data/allhorse/arima2026_waku.json")).read_text(encoding="utf-8"))
    lack = [n for n in d["H"] if n not in d["quotes"] or n not in d["horses"]]
    if lack and not no_voice:
        sys.exit(f"コメントか文が無い馬がいる: {lack}")
    for n in lack:
        d["quotes"][n] = {"who": "（未取得）", "quote": "（ここに陣営の言葉が入る）" * 3, "source": ""}
    for q in d["quotes"].values():
        q["who_say"] = q["who"].replace("斉藤崇", "斉藤").replace("加藤士", "加藤").replace("杉山晴", "杉山").replace("手塚久", "手塚")
        q["short"] = re.sub(r"【.*", "", q["source"]).replace("（netkeiba掲載）", "").replace("（馬トク）", "").strip() or "出典"
    work = SIM / f"work_{d['prefix']}"
    work.mkdir(parents=True, exist_ok=True)
    T = Text(work, F("bold"))
    if os.environ.get("LOCAL_PHOTO"):
        fake = {"author": "test", "license": "test", "title": "test", "license_url": ""}
        P = {k: (Path(os.environ["LOCAL_PHOTO"]), v, fake) for k, v in d["photos"].items()}
    else:
        P = {} if no_voice else fetch_photos(d, work)
    miss = set(d["photos"]) - set(P)
    if miss and not no_voice:
        sys.exit(f"写真が取れない: {miss}")
    globals()["l_horse"] = cued(l_horse)
    bgm = None if no_voice else "bgm_orchestra12"
    jobs = {"long": lambda: lav.build(d, plan_long(d, only), "long", (1920, 1080), work, speaker(work, no_voice), T, P, free_bgm=bgm),
            "short": lambda: lav.build(d, plan_short(d, only), "short", (1080, 1920), work, speaker(work, no_voice, "+25%"), T, P, free_bgm=bgm)}
    for f in jobs.values():
        f()
    thumb(d, P, (1920, 1080), SIM / f"{d['prefix']}_thumb.jpg", work)
    thumb(d, P, (1080, 1920), SIM / f"{d['prefix']}_short_thumb.jpg", work)
    seen, cr = set(), []
    for c in P.values():
        if c[2]["title"] not in seen:
            seen.add(c[2]["title"])
            cr.append(f"\"{c[2]['title'].removeprefix('File:')}\" by {c[2]['author']}, {c[2]['license']} {c[2]['license_url']}")
    src = sorted({q["source"] for n, q in d["quotes"].items() if n in d["H"]})
    (SIM / f"{d['prefix']}_meta.json").write_text(json.dumps({"credits": cr, "sources": src}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
