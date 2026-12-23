#!/usr/bin/env python3
"""年末まとめ動画（横・ショート・サムネ）を sim/year<年>_summary.json の数字だけで作る。

企画（第2引数）:
  jockey_win   … 1年間この騎手の単勝を全部買ったら（回収率ランキング）
  jockey_place … 同じく複勝
  take         … 武豊を1年間全部買ったら
  odds_band    … 単勝オッズ1倍台を全部買ったら（オッズ帯ごとの回収率）
  payouts      … 年間最高配当ランキング
  trainer      … 調教師の単勝・複勝回収率
  waku         … 競馬場ごとの有利な枠
  g1           … G1勝ち馬まとめ
出力: sim/year<年>_<企画>_long.mp4 / _short.mp4 / _thumb.jpg / _short_thumb.jpg / _meta.json
数字は summary.json から読むだけで、手で書かない。「人気」という言葉は使わない。

使い方: python scripts/year_roi_video.py sim/year2026_summary.json jockey_win [--no-voice]
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from race_trend_video import GREEN, INK, PAPER, RED, SUB, WHITE, Scene, speaker  # noqa: E402,F401
from seat_odds_video import YEL  # noqa: E402
from sire_ranking_video import Text, fit, run  # noqa: E402
from sim_dream_race import find_font  # noqa: E402

SIM = Path("sim")
DARK = "0x101010"
ORANGE = "0xFF3B30"
SRC = "集計：2026年のJRA全レース結果（netkeiba）をもとに独自集計。100円ずつ買った場合"


def pct(v: float) -> str:
    return f"{v:.1f}%"


def say_pct(v: float) -> str:
    i, d = divmod(round(v * 10), 10)
    return f"{i}てん{d}パーセント" if d else f"{i}パーセント"


def yen(v: int) -> str:
    return f"{v:,}円"


def jname(r: dict) -> str:
    return r.get("full") or r.get("name") or ""


def tname(r: dict) -> str:
    n = r.get("full") or (r.get("name") or "").split(" ")[-1]
    return n


# ---------------------------------------------------------------- 共通の場面
def sc_title(lines, tag, sub=None):
    """黒地に極太の問い（サムネと同じ型）"""
    def f(dur, out, T, work, size):
        w, h = size
        s = Scene(w, h, dur, T, work)
        s.rect(DARK, w, h, 0, 0)
        s.text(f" {tag} ", "(w-text_w)/2", 50 if w > h else 340, 56 if w > h else 64, WHITE, box="0xD7261E")
        y = 190 if w > h else 520
        for k, (txt, color, sz) in enumerate(lines):
            sz = sz if w > h else int(sz * 1.05)
            s.text(txt, "(w-text_w)/2", y, sz, color, at=0.25 * k, maxw=(w - 160))
            y += int(sz * 1.25)
        if sub:
            s.text(sub, 80 if w > h else "(w-text_w)/2", h - 120 if w > h else h - 300, 40, SUB, maxw=w - 160)
        s.render(out)
    return f


def sc_rule(lines):
    def f(dur, out, T, work, size):
        w, h = size
        s = Scene(w, h, dur, T, work)
        s.text("ルール", 100 if w > h else 80, 80 if w > h else 260, 64, GREEN)
        y = 220 if w > h else 420
        for k, t in enumerate(lines):
            s.text(t, 100 if w > h else 80, y, 56 if w > h else 54, INK, at=0.4 + 0.5 * k, maxw=w - 200)
            y += 110
        s.text(SRC, 100 if w > h else 60, h - 70, 24, SUB, maxw=w - 120)
        s.render(out)
    return f


def sc_table(title, rows, value_label, hi=None, note=None):
    """順位表。rows = [(左, 名前, 値の文字, 値の数（棒の長さ）, 補足), ...]"""
    def f(dur, out, T, work, size):
        w, h = size
        s = Scene(w, h, dur, T, work)
        horiz = w > h
        s.text(title, 80, 40 if horiz else 200, 60 if horiz else 64, GREEN, maxw=w - 160)
        s.text(value_label, w - (420 if horiz else 360), 60 if horiz else 220, 34, SUB)
        top = 160 if horiz else 420
        gap = min(110 if horiz else 170, (h - top - (140 if horiz else 380)) // max(len(rows), 1))
        if not horiz:      # 縦は画面の真ん中あたりに（下はショートのボタンで隠れる）
            top = max(top, (h - len(rows) * gap) // 2 - 120)
        lw = max((len(r[0]) for r in rows), default=2)
        name_x = 100 + int(lw * gap * 0.42) + 30
        vmax = max((r[3] for r in rows), default=1) or 1
        for j, (left, name, vtxt, v, sub) in enumerate(rows):
            y = top + j * gap
            at = 0.3 + 0.25 * j
            red = hi is not None and hi(v)
            barw = int((w - 160) * min(v / vmax, 1.0))
            s.rect("0xE8E2D5" if not red else "0xF6D5D2", max(barw, 4), gap - 14, 80, y - 6, at=at)
            s.text(left, 100, y + 6, int(gap * 0.42), SUB, at=at)
            s.text(name, name_x, y, int(gap * 0.5), INK, at=at, maxw=int((w * 0.52 if horiz else w - 380) - name_x))
            s.text(vtxt, w - (420 if horiz else 360), y, int(gap * 0.52), RED if red else INK, at=at)
            if sub and horiz:
                s.text(sub, int(w * 0.52), y + 10, int(gap * 0.34), SUB, at=at, maxw=int(w * 0.18))
        if note:
            s.text(note, 80, h - (110 if horiz else 260), 34, SUB, maxw=w - 160)
        s.text(SRC, 80, h - 60, 22, SUB, maxw=w - 120)
        s.render(out)
    return f


def sc_card(rank_tag, name, big_value, big_label, facts, color=RED):
    """1位などを大きく見せる"""
    def f(dur, out, T, work, size):
        w, h = size
        s = Scene(w, h, dur, T, work)
        horiz = w > h
        dy = 0 if horiz else 160
        s.text(f" {rank_tag} ", 100 if horiz else "(w-text_w)/2", 70 if horiz else 260 + dy, 64, WHITE, box=GREEN)
        s.text(name, 100 if horiz else "(w-text_w)/2", 200 if horiz else 480 + dy, 130, INK, at=0.3, maxw=w - 160)
        s.text(big_label, 100 if horiz else "(w-text_w)/2", 420 if horiz else 740 + dy, 56 if horiz else 64, SUB, at=0.8)
        s.text(big_value, 100 if horiz else "(w-text_w)/2", 500 if horiz else 840 + dy, 200 if horiz else 230, color, at=1.0, maxw=w - 160)
        y = 780 if horiz else 1180 + dy
        for k, t in enumerate(facts):
            s.text(t, 100 if horiz else "(w-text_w)/2", y, 46 if horiz else 52, INK, at=1.6 + 0.3 * k, maxw=w - 160)
            y += 70 if horiz else 84
        s.text(SRC, 100 if horiz else 60, h - 60, 22, SUB, maxw=w - 120)
        s.render(out)
    return f


def sc_end(lines):
    def f(dur, out, T, work, size):
        w, h = size
        s = Scene(w, h, dur, T, work)
        s.rect(DARK, w, h, 0, 0)
        y = 260 if w > h else 600
        for k, (txt, color, sz) in enumerate(lines):
            s.text(txt, "(w-text_w)/2", y, sz if w > h else int(sz * 0.8), color, at=0.3 * k, maxw=w - 160)
            y += int(sz * 1.4)
        s.render(out)
    return f


# ---------------------------------------------------------------- 企画
def ep_jockey(d, kind):
    key, label, word = (("jockey_win", "win_roi", "単勝") if kind == "jockey_win" else ("jockey_place", "place_roi", "複勝"))
    rows = d[key]
    n100 = sum(1 for r in rows if r[label] >= 100)
    top, worst = rows[:10], rows[-1]
    first = top[0]
    q = f"1年間この騎手の{word}を全部買ったら？"
    L = [
        ("title", sc_title([(f"2026年", WHITE, 110), (f"騎手の{word}を", WHITE, 150), ("全部買ったら", YEL, 170),
                            ("回収率は？", ORANGE, 190)], "2026年 まとめ"),
         f"2026年、JRAの全レースで、ある騎手の{word}を1年間ずっと買い続けたら、お金は増えたのか。騎手ごとの回収率を、全部集計しました。", 7),
        ("rule", sc_rule([f"2026年のJRA全{d['races']:,}レースが対象", f"騎手が乗った馬の{word}を、毎回100円ずつ買う",
                          f"1年で{d['min_rides']}回以上乗った騎手{len(rows)}人で比べる", "回収率100%を超えたらプラス"]),
         f"ルールです。対象は2026年のJRA全{d['races']}レース。騎手が乗った馬の{word}を毎回100円ずつ買います。"
         f"1年で{d['min_rides']}回以上乗った{len(rows)}人の騎手で比べます。回収率が100パーセントを超えたら、プラスです。", 9),
        ("table", sc_table(f"{word}回収率ランキング 10位〜4位",
                           [(f"{i + 1}位", jname(r), pct(r[label]), r[label], f"{r['rides']}回騎乗") for i, r in enumerate(top[3:10], 3)][::-1],
                           f"{word}回収率", hi=lambda v: v >= 100),
         "まずは10位から4位。" + "、".join(f"{i + 1}位は{jname(r)}騎手で{say_pct(r[label])}" for i, r in list(enumerate(top[:10]))[9:2:-1][:3]) + "。", 10),
    ]
    for i in (2, 1):
        r = top[i]
        L.append(("card", sc_card(f"{i + 1}位", f"{jname(r)}騎手", pct(r[label]), f"{word}回収率",
                                  [f"{r['rides']}回騎乗・{r['wins']}勝", f"100円ずつ買うと {yen(r['spent'])} → {yen(r['win_back'] if word == '単勝' else r['place_back'])}"]),
                  f"{i + 1}位は{jname(r)}騎手。{r['rides']}回乗って、{word}の回収率は{say_pct(r[label])}でした。", 7))
    back = first["win_back"] if word == "単勝" else first["place_back"]
    best = first.get("best") or {}
    facts = [f"{first['rides']}回騎乗・{first['wins']}勝", f"100円ずつ買うと {yen(first['spent'])} → {yen(back)}"]
    if word == "単勝" and best:
        facts.append(f"一番の大当たり：{best['date'][5:7].lstrip('0')}月 {best['race_name'] or best['venue'] + str(best['race_no']) + 'R'} {best['horse']} 単勝{yen(best['yen'])}")
    L.append(("answer", sc_card("1位", f"{jname(first)}騎手", pct(first[label]), f"{word}回収率", facts, color=RED),
              f"そして1位は、{jname(first)}騎手。{word}の回収率は、{say_pct(first[label])}。"
              f"1年間、{first['rides']}回全部買うと、{first['spent']:,}円が{back:,}円になりました。", 9))
    L.append(("worst", sc_card("いちばん低かった", f"{jname(worst)}騎手", pct(worst[label]), f"{word}回収率",
                               [f"{worst['rides']}回騎乗・{worst['wins']}勝"], color=SUB),
              f"逆に一番低かったのは、{jname(worst)}騎手で{say_pct(worst[label])}でした。", 6))
    L.append(("end", sc_end([(f"回収率100%を超えた騎手", WHITE, 80), (f"{len(rows)}人中 {n100}人", YEL, 140)]),
              f"1年間買い続けてプラスになった騎手は、{len(rows)}人中{n100}人でした。", 6))
    S = [
        ("title", sc_title([("騎手の" + word + "を", WHITE, 150), ("1年間", WHITE, 150), ("全部買ったら？", YEL, 170)], "2026年"),
         f"2026年、騎手の{word}を1年間全部買ったら、一番儲かったのは誰？", 4),
        ("table", sc_table(f"{word}回収率 3位〜2位", [(f"{i + 1}位", jname(r), pct(r[label]), r[label], "") for i, r in [(2, top[2]), (1, top[1])]], ""),
         f"3位は{jname(top[2])}騎手、2位は{jname(top[1])}騎手。", 5),
        ("answer", sc_card("1位", f"{jname(first)}騎手", pct(first[label]), f"{word}回収率", [f"{first['rides']}回騎乗"]),
         f"1位は{jname(first)}騎手、回収率{say_pct(first[label])}でした。", 5),
        ("end", sc_end([("10位までと最下位は", WHITE, 80), ("横長の本編で", YEL, 110)]), "10位までと一番低かった騎手は、本編で。", 3),
    ]
    meta = {"title": f"2026年、騎手の{word}を1年間全部買ったら回収率は？…1位は{pct(first[label])}",
            "short_title": f"騎手の{word}を1年間全部買ったら、一番儲かったのは誰？ #shorts",
            "answer": f"{jname(first)} {pct(first[label])}",
            "thumb": [("騎手の" + word, WHITE, 0), ("1年間", WHITE, 0), ("全部買ったら", YEL, 0), ("回収率は？", ORANGE, 0)],
            "tags": f"競馬,騎手,{word},回収率,2026年,JRA,競馬データ,{jname(first)}"}
    return L, S, meta


def ep_take(d):
    t = d["take"]
    allw = d["jockey_win"]
    avg_w = sum(r["win_roi"] * r["rides"] for r in allw) / max(sum(r["rides"] for r in allw), 1)
    avg_p = sum(r["place_roi"] * r["rides"] for r in allw) / max(sum(r["rides"] for r in allw), 1)
    best = t.get("best") or {}
    months = t.get("months", {})
    L = [
        ("title", sc_title([("武豊を", WHITE, 170), ("1年間", WHITE, 150), ("全部買ったら", YEL, 170), ("いくら？", ORANGE, 190)], "2026年 まとめ"),
         "武豊が2026年に乗った馬を、1年間全部買い続けたら、いくらになったのか。単勝と複勝で計算しました。", 6),
        ("rule", sc_rule([f"2026年に武豊が乗ったJRAのレース {t['rides']}回", "単勝・複勝を毎回100円ずつ買う", f"比べる：{d['min_rides']}回以上乗った騎手全体の平均"]),
         f"2026年、武豊はJRAで{t['rides']}回乗りました。その馬の単勝と複勝を、毎回100円ずつ買います。", 6),
        ("table", sc_table("武豊の月ごとの単勝回収率", [(m[5:7].lstrip("0") + "月", f"{a['rides']}回 {a['wins']}勝", pct(a["win_roi"]), a["win_roi"], "")
                                                  for m, a in months.items()], "単勝回収率", hi=lambda v: v >= 100),
         "月ごとに見ると、" + "、".join(f"{m[5:7].lstrip('0')}月が{say_pct(a['win_roi'])}" for m, a in sorted(months.items(), key=lambda x: -x[1]["win_roi"])[:2]) + "と高くなっています。", 9),
        ("answer", sc_card("単勝を全部買ったら", "武豊", pct(t["win_roi"]), "単勝回収率",
                           [f"{yen(t['spent'])} → {yen(t['win_back'])}", f"騎手全体の平均は {pct(avg_w)}"]),
         f"結果は、単勝の回収率が{say_pct(t['win_roi'])}。{t['spent']:,}円が{t['win_back']:,}円になりました。騎手全体の平均は{say_pct(avg_w)}です。", 8),
        ("card", sc_card("複勝を全部買ったら", "武豊", pct(t["place_roi"]), "複勝回収率",
                         [f"{yen(t['spent'])} → {yen(t['place_back'])}", f"騎手全体の平均は {pct(avg_p)}"]),
         f"複勝では{say_pct(t['place_roi'])}。騎手全体の平均は{say_pct(avg_p)}でした。", 7),
    ]
    if best:
        L.append(("card", sc_card("一番の大当たり", best["horse"], yen(best["yen"]), f"{best['date'][5:7].lstrip('0')}月{best['date'][8:10].lstrip('0')}日 {best['race_name'] or best['venue']}",
                                   [f"単勝{best['odds']}倍"]),
                  f"一番の大当たりは、{best['horse']}。単勝は{best['yen']:,}円でした。", 6))
    if t.get("graded_wins"):
        g = t["graded_wins"]
        L.append(("table", sc_table("2026年 武豊の重賞勝ち", [(x["grade"], x["race_name"], x["horse"], 1, "") for x in g[:9]], ""),
                  f"2026年の重賞勝ちは{len(g)}つ。" + "、".join(f"{x['race_name']}の{x['horse']}" for x in g[:3]) + "などです。", 8))
    L.append(("end", sc_end([("武豊を1年間全部買ったら", WHITE, 70), (f"単勝 {pct(t['win_roi'])}", YEL, 120), (f"複勝 {pct(t['place_roi'])}", YEL, 120)]),
              f"武豊を1年間全部買うと、単勝{say_pct(t['win_roi'])}、複勝{say_pct(t['place_roi'])}でした。", 6))
    S = [
        ("title", sc_title([("武豊を", WHITE, 170), ("1年間全部", WHITE, 150), ("買ったら？", YEL, 180)], "2026年"),
         "武豊を1年間全部買ったら、いくらになった？", 3.5),
        ("answer", sc_card("単勝を全部買ったら", "武豊", pct(t["win_roi"]), "単勝回収率", [f"{yen(t['spent'])} → {yen(t['win_back'])}"]),
         f"{t['rides']}回全部、単勝を買うと、回収率は{say_pct(t['win_roi'])}。", 5),
        ("card", sc_card("複勝なら", "武豊", pct(t["place_roi"]), "複勝回収率", []), f"複勝なら{say_pct(t['place_roi'])}でした。", 4),
        ("end", sc_end([("月ごと・一番の大当たりは", WHITE, 70), ("横長の本編で", YEL, 110)]), "月ごとの成績と一番の大当たりは本編で。", 3),
    ]
    meta = {"title": f"武豊を2026年1年間全部買ったら…単勝の回収率は{pct(t['win_roi'])}だった",
            "short_title": "武豊を1年間全部買ったら、いくらになった？ #shorts", "answer": pct(t["win_roi"]),
            "thumb": [("武豊を", WHITE, 0), ("1年間全部", WHITE, 0), ("買ったら", YEL, 0), ("いくら？", ORANGE, 0)],
            "tags": "競馬,武豊,回収率,単勝,複勝,2026年,JRA,競馬データ", "photo": "Yutaka Take 2024.jpg"}
    return L, S, meta


def ep_odds(d):
    b = d["odds_band"]
    one = b[0]
    lo = d["lowest_odds_horse"]
    L = [
        ("title", sc_title([("単勝1倍台を", WHITE, 160), ("1年間", WHITE, 150), ("全部買ったら", YEL, 170), ("回収率は？", ORANGE, 190)], "2026年 まとめ"),
         "単勝オッズ1倍台、いわゆる鉄板と言われる馬を、2026年に1年間全部買い続けたら、お金は増えたのか。オッズごとに計算しました。", 7),
        ("rule", sc_rule([f"2026年のJRA全{d['races']:,}レース", "単勝オッズ（最終）ごとに分けて、全部100円ずつ買う", "単勝と複勝の回収率を比べる"]),
         "2026年の全レースの馬を、確定した単勝オッズごとに分けて、全部100円ずつ買います。", 6),
        ("table", sc_table("単勝オッズ別 単勝回収率", [(x["band"], f"{x['rides']:,}頭 勝率{x['win_rate']}%", pct(x["win_roi"]), x["win_roi"], "") for x in b],
                           "単勝回収率", hi=lambda v: v >= 100),
         "オッズ別の単勝回収率です。" + "、".join(f"{x['band']}は{say_pct(x['win_roi'])}" for x in b[1:4]) + "。", 10),
        ("answer", sc_card("単勝1倍台を全部買ったら", f"{one['rides']:,}頭", pct(one["win_roi"]), "単勝回収率",
                           [f"勝率 {one['win_rate']}%", f"複勝なら {pct(one['place_roi'])}"]),
         f"そして単勝1倍台。{one['rides']}頭を全部買うと、勝率は{one['win_rate']}パーセント、単勝の回収率は{say_pct(one['win_roi'])}でした。複勝なら{say_pct(one['place_roi'])}です。", 9),
        ("card", sc_card("毎レース 一番オッズの低い馬を買ったら", f"{lo['rides']:,}レース", pct(lo["win_roi"]), "単勝回収率",
                         [f"勝率 {lo['win_rate']}%", f"複勝回収率 {pct(lo['place_roi'])}"]),
         f"毎レース、単勝オッズが一番低い馬を買い続けると、勝率{lo['win_rate']}パーセント、単勝回収率は{say_pct(lo['win_roi'])}でした。", 8),
        ("table", sc_table("単勝オッズ別 複勝回収率", [(x["band"], f"複勝率{x['place_rate']}%", pct(x["place_roi"]), x["place_roi"], "") for x in b],
                           "複勝回収率", hi=lambda v: v >= 100),
         "複勝で見ると、" + "、".join(f"{x['band']}は{say_pct(x['place_roi'])}" for x in sorted(b, key=lambda x: -x["place_roi"])[:2]) + "が高くなっています。", 9),
        ("end", sc_end([("単勝1倍台を全部買ったら", WHITE, 70), (f"回収率 {pct(one['win_roi'])}", YEL, 130)]),
         f"鉄板の単勝1倍台を1年間全部買うと、回収率は{say_pct(one['win_roi'])}でした。", 5),
    ]
    S = [
        ("title", sc_title([("単勝1倍台を", WHITE, 160), ("1年間全部", WHITE, 150), ("買ったら？", YEL, 180)], "2026年"),
         "単勝1倍台の馬を、1年間全部買ったら？", 3.5),
        ("answer", sc_card("単勝1倍台を全部買ったら", f"{one['rides']:,}頭", pct(one["win_roi"]), "単勝回収率", [f"勝率 {one['win_rate']}%"]),
         f"{one['rides']}頭全部買うと、勝率{one['win_rate']}パーセント、回収率は{say_pct(one['win_roi'])}。", 5),
        ("end", sc_end([("オッズ別の回収率は", WHITE, 80), ("横長の本編で", YEL, 110)]), "オッズ別の回収率は本編で。", 3),
    ]
    meta = {"title": f"単勝1倍台を2026年1年間全部買ったら…回収率は{pct(one['win_roi'])}だった",
            "short_title": "単勝1倍台を1年間全部買ったら、勝った？ #shorts", "answer": pct(one["win_roi"]),
            "thumb": [("単勝1倍台を", WHITE, 0), ("1年間", WHITE, 0), ("全部買ったら", YEL, 0), ("回収率は？", ORANGE, 0)],
            "tags": "競馬,単勝,オッズ,回収率,2026年,JRA,競馬データ,鉄板"}
    return L, S, meta


def ep_payouts(d):
    t3 = d["top_payouts"]["3連単"]
    first = t3[0]

    def nm(x):
        return x["race_name"] or f"{x['venue']}{x['race_no']}R"
    L = [
        ("title", sc_title([("2026年", WHITE, 120), ("一番の高配当は", WHITE, 150), ("いくら？", YEL, 200)], "2026年 まとめ"),
         "2026年のJRAで、一番高い配当はいくらだったのか。年間の高配当をランキングにしました。", 6),
        ("table", sc_table("3連単 高配当 10位〜4位", [(f"{i + 1}位", f"{x['date'][5:7].lstrip('0')}/{x['date'][8:10].lstrip('0')} {nm(x)}", yen(x["yen"]), x["yen"], "")
                                                  for i, x in enumerate(t3[3:10], 3)][::-1], "払戻（100円）"),
         "3連単の高配当、10位から4位です。", 9),
    ]
    for i in (2, 1):
        x = t3[i]
        L.append(("card", sc_card(f"{i + 1}位", nm(x), yen(x["yen"]), f"{x['date'][:4]}年{x['date'][5:7].lstrip('0')}月{x['date'][8:10].lstrip('0')}日 {x['venue']}",
                                  ["→".join(x["horses"])]),
                  f"{i + 1}位は{x['date'][5:7].lstrip('0')}月の{nm(x)}。{x['yen']:,}円でした。", 6))
    L.append(("answer", sc_card("1位", nm(first), yen(first["yen"]), f"{first['date'][:4]}年{first['date'][5:7].lstrip('0')}月{first['date'][8:10].lstrip('0')}日 {first['venue']}",
                                ["→".join(first["horses"])]),
              f"そして1位は、{first['date'][5:7].lstrip('0')}月{first['date'][8:10].lstrip('0')}日、{first['venue']}の{nm(first)}。3連単、{first['yen']:,}円です。", 8))
    others = [(k, d["top_payouts"][k][0]) for k in ("単勝", "複勝", "馬連", "馬単", "3連複") if d["top_payouts"].get(k)]
    L.append(("table", sc_table("ほかの券種の最高配当", [(k, nm(x), yen(x["yen"]), x["yen"], "") for k, x in others], "払戻（100円）"),
              "ほかの券種の最高配当です。" + "、".join(f"{k}は{x['yen']:,}円" for k, x in others[:3]) + "。", 9))
    L.append(("end", sc_end([("2026年 最高配当", WHITE, 80), (yen(first["yen"]), YEL, 150)]), f"2026年の最高配当は、{first['yen']:,}円でした。", 5))
    S = [
        ("title", sc_title([("2026年", WHITE, 120), ("一番の高配当は", WHITE, 150), ("いくら？", YEL, 200)], "2026年"), "2026年、一番の高配当はいくら？", 3.5),
        ("answer", sc_card("3連単 1位", nm(first), yen(first["yen"]), first["date"], []), f"1位は{nm(first)}の3連単、{first['yen']:,}円。", 5),
        ("end", sc_end([("10位までは", WHITE, 80), ("横長の本編で", YEL, 110)]), "10位までは本編で。", 3),
    ]
    meta = {"title": f"2026年の競馬、一番の高配当はいくら？…3連単ランキング1位は{yen(first['yen'])}",
            "short_title": "2026年の競馬、一番の高配当はいくらだった？ #shorts", "answer": yen(first["yen"]),
            "thumb": [("2026年", WHITE, 0), ("一番の高配当は", WHITE, 0), ("いくら？", YEL, 0)],
            "tags": "競馬,高配当,3連単,万馬券,2026年,JRA,競馬データ"}
    return L, S, meta


def ep_trainer(d):
    w, p = d["trainer_win"], d["trainer_place"]
    first, pf = w[0], p[0]
    L = [
        ("title", sc_title([("調教師の", WHITE, 150), ("1年間全部", WHITE, 150), ("買ったら", YEL, 170), ("一番儲かるのは？", ORANGE, 150)], "2026年 まとめ"),
         "2026年、ある厩舎の馬を1年間全部買い続けたら、一番儲かったのはどこか。調教師ごとの回収率を集計しました。", 6),
        ("rule", sc_rule([f"2026年に{d['min_starts']}回以上出走させた調教師 {len(w)}人", "その厩舎の馬の単勝・複勝を毎回100円ずつ買う"]),
         f"{d['min_starts']}回以上出走させた{len(w)}人の調教師で比べます。", 5),
        ("table", sc_table("調教師 単勝回収率 10位〜2位", [(f"{i + 1}位", tname(r), pct(r["win_roi"]), r["win_roi"], f"{r['rides']}回") for i, r in enumerate(w[1:10], 1)][::-1],
                           "単勝回収率", hi=lambda v: v >= 100),
         "単勝回収率の10位から2位です。" + "、".join(f"{i + 1}位は{tname(r)}調教師で{say_pct(r['win_roi'])}" for i, r in [(2, w[2]), (1, w[1])]) + "。", 10),
        ("answer", sc_card("単勝回収率 1位", f"{tname(first)}調教師", pct(first["win_roi"]), "単勝回収率",
                           [f"{first['rides']}回出走・{first['wins']}勝", f"{yen(first['spent'])} → {yen(first['win_back'])}"]),
         f"1位は{tname(first)}調教師。単勝回収率は{say_pct(first['win_roi'])}でした。", 7),
        ("card", sc_card("複勝回収率 1位", f"{tname(pf)}調教師", pct(pf["place_roi"]), "複勝回収率", [f"{pf['rides']}回出走"]),
         f"複勝では、{tname(pf)}調教師が{say_pct(pf['place_roi'])}で1位でした。", 6),
        ("end", sc_end([("単勝回収率100%超えの厩舎", WHITE, 70), (f"{len(w)}人中 {sum(1 for r in w if r['win_roi'] >= 100)}人", YEL, 130)]),
         f"単勝で100パーセントを超えた調教師は、{len(w)}人中{sum(1 for r in w if r['win_roi'] >= 100)}人でした。", 5),
    ]
    S = [
        ("title", sc_title([("厩舎を", WHITE, 160), ("1年間全部", WHITE, 150), ("買ったら？", YEL, 180)], "2026年"), "厩舎の馬を1年間全部買ったら、一番儲かったのは？", 4),
        ("answer", sc_card("単勝回収率 1位", f"{tname(first)}調教師", pct(first["win_roi"]), "単勝回収率", []), f"1位は{tname(first)}調教師、{say_pct(first['win_roi'])}。", 5),
        ("end", sc_end([("10位までは", WHITE, 80), ("横長の本編で", YEL, 110)]), "10位までは本編で。", 3),
    ]
    meta = {"title": f"厩舎の馬を2026年1年間全部買ったら…単勝回収率1位は{pct(first['win_roi'])}",
            "short_title": "厩舎の馬を1年間全部買ったら、一番儲かったのは？ #shorts", "answer": f"{tname(first)} {pct(first['win_roi'])}",
            "thumb": [("厩舎の馬を", WHITE, 0), ("1年間全部", WHITE, 0), ("買ったら", YEL, 0), ("回収率は？", ORANGE, 0)],
            "tags": f"競馬,調教師,厩舎,回収率,2026年,JRA,競馬データ,{tname(first)}"}
    return L, S, meta


def ep_waku(d):
    wk = d["waku"]
    courses = []
    for c, rows in wk.items():
        if sum(r["rides"] for r in rows) < 800:
            continue
        best = max(rows, key=lambda r: r["win_rate"])
        worst = min(rows, key=lambda r: r["win_rate"])
        courses.append((best["win_rate"] - worst["win_rate"], c, best, worst, rows))
    courses.sort(key=lambda x: -x[0])
    top = courses[:5]
    gap, c0, b0, w0, rows0 = top[0]
    L = [
        ("title", sc_title([("競馬場で", WHITE, 150), ("有利な枠は", WHITE, 160), ("こんなに違う", YEL, 170)], "2026年 まとめ"),
         "競馬場によって、有利な枠はどれくらい違うのか。2026年の全レースで、枠ごとの勝率を集計しました。", 6),
    ]
    for k, (g, c, b, w_, rows) in list(enumerate(top))[::-1]:     # 差が一番大きいコースを最後（答え）に
        L.append(("answer" if k == 0 else "table", sc_table(f"{c} 枠ごとの勝率（2026年）", [(f"{r['waku']}枠", f"{r['rides']}頭", f"{r['win_rate']}%", r["win_rate"], f"単勝回収率{pct(r['win_roi'])}") for r in rows],
                                    "勝率", hi=lambda v, bb=b: v == bb["win_rate"]),
                  ("そして、枠の差が一番大きかったのが、" if k == 0 else "") + f"{c}。一番勝ったのは{b['waku']}枠で勝率{b['win_rate']}パーセント、一番低いのは{w_['waku']}枠で{w_['win_rate']}パーセントでした。", 8))
    L.append(("end", sc_end([("枠の差が一番大きかったのは", WHITE, 70), (c0, YEL, 140)]), f"枠の差が一番大きかったのは、{c0}でした。", 5))
    S = [
        ("title", sc_title([("枠の差が", WHITE, 160), ("一番大きい", WHITE, 160), ("競馬場は？", YEL, 180)], "2026年"), "2026年、枠の有利不利が一番大きかったコースは？", 4),
        ("answer", sc_card("答え", c0, f"{b0['waku']}枠 {b0['win_rate']}%", "一番勝った枠の勝率", [f"{w0['waku']}枠は {w0['win_rate']}%"]),
         f"答えは{c0}。{b0['waku']}枠の勝率が{b0['win_rate']}パーセント、{w0['waku']}枠は{w0['win_rate']}パーセントでした。", 6),
        ("end", sc_end([("ほかの競馬場は", WHITE, 80), ("横長の本編で", YEL, 110)]), "ほかのコースは本編で。", 3),
    ]
    meta = {"title": f"競馬場で有利な枠はこんなに違う…2026年 枠の差が一番大きかったのは{c0}",
            "short_title": "2026年、枠の有利不利が一番大きかったコースは？ #shorts", "answer": c0,
            "thumb": [("有利な枠", WHITE, 0), ("競馬場で", WHITE, 0), ("こんなに違う", YEL, 0)],
            "tags": "競馬,枠順,有利な枠,競馬場,2026年,JRA,競馬データ"}
    return L, S, meta


def ep_g1(d):
    g = d["g1"]
    upset = max(g, key=lambda x: x["odds"] or 0)
    L = [("title", sc_title([("2026年", WHITE, 120), ("G1勝ち馬", WHITE, 170), ("全部まとめ", YEL, 170)], "2026年 まとめ"),
          f"2026年のJRAのG1、{len(g)}レースの勝ち馬を一気に振り返ります。", 5)]
    for k in range(0, len(g), 8):
        part = g[k:k + 8]
        L.append(("table", sc_table("2026年 G1勝ち馬", [(x["date"][5:7].lstrip("0") + "月", x["race_name"], x["horse"], 1, f"{x['jockey']} 単勝{x['odds']}倍") for x in part], ""),
                  "、".join(f"{x['race_name']}は{x['horse']}" for x in part) + "。", max(8, 2.2 * len(part))))
    L.append(("answer", sc_card("一番の波乱", upset["horse"], f"単勝{upset['odds']}倍", upset["race_name"], [f"単勝 {yen(upset['win_yen'])}"]),
              f"一番の波乱は{upset['race_name']}の{upset['horse']}。単勝{upset['odds']}倍でした。", 6))
    L.append(("end", sc_end([("2026年のG1", WHITE, 80), (f"全{len(g)}レース", YEL, 140)]), "2026年のG1を振り返りました。", 4))
    S = [
        ("title", sc_title([("2026年のG1", WHITE, 150), ("一番の波乱は？", YEL, 170)], "2026年"), "2026年のG1、一番の波乱はどのレース？", 3.5),
        ("answer", sc_card("一番の波乱", upset["horse"], f"単勝{upset['odds']}倍", upset["race_name"], []), f"答えは{upset['race_name']}の{upset['horse']}、単勝{upset['odds']}倍。", 5),
        ("end", sc_end([("全G1の勝ち馬は", WHITE, 80), ("横長の本編で", YEL, 110)]), "全G1の勝ち馬は本編で。", 3),
    ]
    meta = {"title": f"2026年のG1勝ち馬 全{len(g)}レースまとめ…一番の波乱は単勝{upset['odds']}倍",
            "short_title": "2026年のG1、一番の波乱はどのレース？ #shorts", "answer": f"{upset['race_name']} {upset['horse']}",
            "thumb": [("2026年", WHITE, 0), ("G1勝ち馬", WHITE, 0), ("全部まとめ", YEL, 0)],
            "tags": "競馬,G1,2026年,勝ち馬,JRA,振り返り"}
    return L, S, meta


EPISODES = {"jockey_win": lambda d: ep_jockey(d, "jockey_win"), "jockey_place": lambda d: ep_jockey(d, "jockey_place"),
            "take": ep_take, "odds_band": ep_odds, "payouts": ep_payouts, "trainer": ep_trainer, "waku": ep_waku, "g1": ep_g1}


# ---------------------------------------------------------------- 組み立て
def build(plan, size, name, work, speak, T, final):
    w, h = size
    lead, tail = (0.3, 0.4) if name == "short" else (0.5, 0.8)
    timed = []
    for k, (kind, fn, text, minimum) in enumerate(plan):
        if "人気" in text:
            raise SystemExit(f"使わない言葉が台本にある: {text}")
        v, vd = speak(text, f"{name}_{k:02d}")
        dur = max(vd + lead + tail, minimum)
        timed.append((kind, fn, v, dur, text))
        print(f"  {name} 場面{k:02d} {kind:<7}{dur:5.1f}秒  {text[:60]}")
    segs = []
    for k, (kind, fn, _v, dur, _t) in enumerate(timed):
        out = work / f"{name}_{k:02d}.mp4"
        fn(dur, out, T, work, size)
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
    i_ans = next((k for k, x in enumerate(timed) if x[0] == "answer"), len(timed) - 1)
    bgm = sb.make_bgm([("calm", max(starts[i_ans], 1)), ("fanfare", 3.5), ("result", max(total - starts[i_ans] - 3.5, 1))],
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
    run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex_script", str(script), "-map", "0:v",
         "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.2f}", str(final)])
    print(f"保存: {final}（{total:.1f}秒）")
    for k, x in enumerate(timed):
        run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{starts[k] + min(x[3] - 0.3, 3.5):.2f}", "-i", str(final),
             "-vframes", "1", "-q:v", "3", str(final.with_name(final.stem + f"_frame_{k:02d}_{x[0]}.jpg"))])
    return timed


def thumb(meta, size, out, T, work, photo=None):
    """伸びている競馬動画のサムネの型: 黒地・極太の文字が画面の半分以上・1行3〜6文字・最後の問いが一番大きい"""
    w, h = size
    s = Scene(w, h, 1.0, T, work)
    s.rect(DARK, w, h, 0, 0)
    if photo:
        if w > h:
            s.photo(photo, 760, 1080, 1160, 0, 0.5, 0.3)
        else:
            s.photo(photo, 1080, 820, 0, 0, 0.5, 0.25)
    s.texts.append(T(" 2026年 まとめ ", 60 if w > h else "(w-text_w)/2", 40 if w > h else (870 if photo else 160), 56, WHITE, box="0xD7261E"))
    lines = meta["thumb"]
    avail_w = (1080 if photo else 1800) if w > h else 1000
    y = 150 if w > h else (980 if photo else 420)
    step = (h - y - 40) // len(lines)
    for k, (txt, color, _) in enumerate(lines):
        last = k == len(lines) - 1
        size_ = fit(txt, avail_w, int(step * (0.95 if last else 0.82)))
        x = 60 if (w > h and photo) else "(w-text_w)/2"
        s.texts.append(T(txt, x, y, size_, color) + ":borderw=14:bordercolor=black:shadowx=7:shadowy=7:shadowcolor=black@0.6")
        y += step
    vid = work / f"thumb_{w}.mp4"
    s.render(vid)
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.5", "-i", str(vid), "-vframes", "1", "-q:v", "2", str(out)])
    print(f"保存: {out}")


def fetch_photo(name, work):
    try:
        import sim_thumbnail as st
        info = st.file_infos(["File:" + name])
        if info:
            p = work / "photo.jpg"
            if st.download(info[0]["url"], p):
                return p, info[0]
    except Exception as e:  # noqa: BLE001
        print(f"[警告] 写真が取れない: {e}")
    return None, None


def main() -> None:
    d = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    ep = sys.argv[2]
    no_voice = "--no-voice" in sys.argv
    year = d["first_date"][:4]
    pre = f"year{year}_{ep}"
    work = SIM / f"work_{pre}"
    work.mkdir(parents=True, exist_ok=True)
    T = Text(work, find_font())
    L, S, meta = EPISODES[ep](d)
    for t in (meta["title"], meta["short_title"]):
        if "人気" in t:
            raise SystemExit("タイトルに使わない言葉がある")
    if not any(x[0] == "answer" for x in L) or not any(x[0] == "answer" for x in S):
        raise SystemExit("答えの場面がない（？で終わるタイトルの答えは動画の中で言う）")
    build(L, (1920, 1080), "long", work, speaker(work, no_voice), T, SIM / f"{pre}_long.mp4")
    build(S, (1080, 1920), "short", work, speaker(work, no_voice, "+22%"), T, SIM / f"{pre}_short.mp4")
    photo, info = fetch_photo(meta["photo"], work) if meta.get("photo") and not no_voice else (None, None)
    thumb(meta, (1920, 1080), SIM / f"{pre}_thumb.jpg", T, work, photo)
    thumb(meta, (1080, 1920), SIM / f"{pre}_short_thumb.jpg", T, work, photo)
    desc = (f"{meta['title']}\n\n2026年のJRA全{d['races']:,}レース（{d['first_date']}〜{d['last_date']}）の結果をもとに、"
            "100円ずつ買った場合で独自に集計しました。\n"
            "※回収率＝払戻の合計÷購入額。取消・除外の馬は数えていません。\n"
            "データ：netkeiba のレース結果・払戻\n")
    if info:
        desc += f"\n写真出典（Wikimedia Commons）※切り抜き・文字入れなどの加工をしています\n\"{info['title'].removeprefix('File:')}\" by {info['author']}, {info['license']} {info['license_url']}\n"
    desc += "\n#競馬 #競馬データ #2026年"
    meta_out = {k: v for k, v in meta.items() if k not in ("thumb", "photo")}
    meta_out["description"] = desc
    (SIM / f"{pre}_meta.json").write_text(json.dumps(meta_out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(meta_out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
