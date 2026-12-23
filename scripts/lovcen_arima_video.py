#!/usr/bin/env python3
"""「菊花賞14着の2冠馬ロブチェン、陣営が出した答えは？」の動画（横 1920×1080・ショート 1080×1920）とサムネを作る。

入力: data/story/lovcen_arima.json（写真・戦績・出典）
陣営のコメントは新聞・netkeiba の記事にある言葉をそのまま使う（作らない・言い換えない）。
タイトルで「答えは？」と伏せるので、答え（有馬記念に出走・ゲート練習・調教を変えた）は横もショートも動画の中で出す。
「人気」という言葉は使わない（単勝オッズで言う）。
使い方: python scripts/lovcen_arima_video.py data/story/lovcen_arima.json [--no-voice]
Pillow / numpy / drawbox は使わない。
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from race_trend_video import GREEN, INK, RED, SUB, WHITE, Scene, speaker  # noqa: E402
from seat_odds_video import YEL, dim  # noqa: E402
from sire_ranking_video import Text, fit, run  # noqa: E402
from sim_dream_race import find_font  # noqa: E402
from yutaka_arima_video import fetch_photos  # noqa: E402
from cine import ACC, SUB, RED, WHITE, Cine  # noqa: E402,F811

SIM = Path("sim")
DARK = "0x101010"
ORANGE = "0xFF3B30"

# 記事にあるとおりの言葉（出典キーは json の sources）
# 「|」は改行してよい切れ目（表示するときだけ使う。言葉は記事のまま）
Q = {
    "cause": ("杉山晴紀 調教師", "（敗因は）|大きく言えば|スタートに|尽きると思う。|あとは距離も。|両方ですね。|"
              "後手で、|なかなか|リカバリーできないまま、|競馬が|終わってしまった", "hochi_int"),
    "matsuyama": ("松山弘平 騎手", "改めて|スタートの大切さを|感じた", "chunichi"),
    "back": ("杉山晴紀 調教師", "菊花賞が|あれだけ負けているので|課題も多いですし、|"
             "課題をクリアした先に|有馬記念が|見えてくれば", "hochi_back"),
    "pressure": ("杉山晴紀 調教師", "２回続けて|惨敗はできないなという|変なプレッシャーを|感じています", "hochi_int"),
    "go": ("杉山晴紀 調教師", "一番負荷のかかる|１週前追い切りを終えて、|今日乗り出しても|問題なかったので|出走させます", "hochi_go"),
    "gate": ("杉山晴紀 調教師", "前走で|ゲートを変な出方をしたので|中間は|入念に練習をしている", "tospo"),
    "train": ("杉山晴紀 調教師", "菊花賞（14着）の|敗戦を踏まえ、|調教も少し|アレンジして|変えています。|"
              "いつもは|ラストで伸ばして|（追って）いたけど|今日は|抱えたまま（馬なり）|という指示", "chunichi"),
    "nakayama": ("杉山晴紀 調教師", "競馬が上手な|タイプの馬。|小回りの中山は|向いている", "netkeiba"),
    "again": ("杉山晴紀 調教師", "当然、|勝ちたいとは|思いますけど、|また強い|ロブチェンの走りを|お見せできるかどうか", "hochi_int"),
}


def said(key: str) -> str:
    """読み上げ・概要欄用（切れ目の印を消す）"""
    return Q[key][1].replace("|", "")


def wrap(s: str, n: int) -> list[str]:
    """「|」の切れ目ごとに、1行 n 文字までつめる。。で終わる切れ目のあとは改行"""
    out, cur = [], ""
    for seg in s.split("|"):
        if cur and len(cur) + len(seg) > n:
            out.append(cur)
            cur = ""
        cur += seg
        if cur.endswith("。") and len(cur) >= n * 0.5:
            out.append(cur)
            cur = ""
    if cur:
        out.append(cur)
    return out


def credit(s, ph, x, y, size=22, color=SUB):
    if ph:
        c = ph[2]
        cap = f"{ph[1]['caption']}　" if ph[1].get("caption") else ""
        s.text(f"{cap}Photo: {c['author'][:40]} / {c['license']}（Wikimedia Commons）", x, y, size, color)


def bg_photo(s, ph, w, h):
    if ph:
        s.photo(ph[0], w, h, 0, 0, ph[1].get("x", 0.5), ph[1].get("y", 0.5))
        dim(s)


# ---------------------------------------------------------------- 場面（size で横・縦を描き分ける）
# 見た目は cine.py の決まりごと（写真の背景・金のアクセント・極太ゴシックと明朝・下から上がる文字）
def _c(size, dur, work, out):
    return Cine(size[0], size[1], dur, work, out.stem)


def _ph(P, *keys):
    for k in keys:
        if P.get(k):
            return P[k]
    return None


def _src(c, txt, hz):
    c.text(txt, 80 if hz else 60, c.h - 56 if hz else c.h - 330, 22, SUB, "bold", None, maxw=c.w - 140, shadow=False)


def _credit(c, ph, hz):
    if ph:
        cr = ph[2]
        cap = f"{ph[1]['caption']}　" if ph[1].get("caption") else ""
        c.text(f"{cap}Photo: {cr['author'][:40]} / {cr['license']}（Wikimedia Commons）",
               "w-text_w-40" if hz else 60, c.h - 34 if hz else c.h - 300, 18, SUB, "bold", None, shadow=False)


def sc_title(d, dur, out, T, work, P, size):
    c = _c(size, dur, work, out)
    hz = size[0] > size[1]
    ph = _ph(P, "title")
    c.bg(ph[0] if ph else None, ph[1].get("x", 0.5) if ph else 0.5, ph[1].get("y", 0.4) if ph else 0.5, "sharp", 0.18)
    c.gradient(0.25 if hz else 0.3, 0.92)
    if hz:
        c.text("有馬記念2026　12.27 中山", 100, 560, 40, ACC, "bold", 0.2)
        c.bar(ACC, 140, 4, 100, 620, 0.3)
        c.text("2冠馬 ロブチェン", 100, 650, 120, WHITE, "black", 0.4)
        c.text("菊花賞14着から、陣営が出した答えは？", 100, 820, 64, WHITE, "serif", 0.9, maxw=1720)
    else:
        c.text("有馬記念2026　12.27 中山", "(w-text_w)/2", 980, 44, ACC, "bold", 0.2)
        c.text("2冠馬", "(w-text_w)/2", 1060, 110, WHITE, "black", 0.4)
        c.text("ロブチェン", "(w-text_w)/2", 1190, 150, WHITE, "black", 0.5, maxw=980)
        c.text("菊花賞14着から", "(w-text_w)/2", 1390, 76, WHITE, "serif", 0.9)
        c.text("陣営が出した答えは？", "(w-text_w)/2", 1490, 80, ACC, "serif", 1.2, maxw=980)
    _credit(c, ph, hz)
    c.render(out)


def sc_record(d, dur, out, T, work, P, size):
    c = _c(size, dur, work, out)
    hz = size[0] > size[1]
    ph = _ph(P, "paddock", "title")
    c.bg(ph[0] if ph else None, mode="blur", dim=0.5)
    if hz and ph:
        c.photo_card(ph[0], 1220, 140, 600, 800, ph[1].get("x", 0.5), ph[1].get("y", 0.4))
    x0 = 100 if hz else 80
    c.chapter("01", "これまでの7戦", x0, 70 if hz else 300, 0.1)
    rows = d["record"]
    top, gap = (200, 112) if hz else (430, 140)
    for j, r in enumerate(rows):
        y = top + j * gap
        at = 0.5 + 0.3 * j
        bad = r["pos"] == "14着"
        win = r["pos"] == "1着"
        c.bar("0x000000", 1000 if hz else 920, gap - 18, x0 - 20, y - 10, at - 0.05, grow=False, alpha=0.35)
        c.text(r["date"], x0, y + 10, 32 if hz else 32, SUB, "bold", at, shadow=False)
        c.text(r["race"], x0 + (260 if hz else 230), y, 50 if hz else 46, WHITE, "bold", at, maxw=520 if hz else 470)
        c.text(r["pos"], x0 + (820 if hz else 740), y - 4, 58, RED if bad else (ACC if win else WHITE), "black", at + 0.1)
    _src(c, "出典：Wikipedia「ロブチェン」", hz)
    _credit(c, ph if hz else None, hz)
    c.render(out)


def sc_kikka(d, dur, out, T, work, P, size):
    c = _c(size, dur, work, out)
    hz = size[0] > size[1]
    ph = _ph(P, "paddock", "title")
    c.bg(ph[0] if ph else None, mode="blur", dim=0.62)
    x = 100 if hz else "(w-text_w)/2"
    c.chapter("02", "10月 菊花賞", 100, 90 if hz else 330, 0.1, center=not hz)
    c.text("単勝 1.8倍", x, 220 if hz else 480, 80, WHITE, "black", 0.4)
    c.text("スタートで立ち上がり、出遅れ", x, 360 if hz else 630, 60 if hz else 54, WHITE, "serif", 1.2, maxw=c.w - 160)
    c.text("14着", x, 470 if hz else 760, 320 if hz else 300, RED, "black", 2.0, rise=60)
    c.text("3冠を逃した2冠馬で、いちばん下の着順", x, 870 if hz else 1150, 50 if hz else 46, ACC, "serif", 2.8, maxw=c.w - 160)
    _src(c, "出典：Wikipedia「ロブチェン」", hz)
    c.render(out)


def sc_quote(d, dur, out, T, work, P, size, key, head=None):
    c = _c(size, dur, work, out)
    hz = size[0] > size[1]
    who, text, src = Q[key]
    ph = _ph(P, "end", "title") if key in ("again", "go") else _ph(P, "paddock", "title")
    c.bg(ph[0] if ph else None, mode="blur", dim=0.6)
    n, sz, gap = (19, 68, 104) if hz else (11, 76, 116)
    lines = wrap(text, n)
    y0 = (300 if hz else 560) if len(lines) <= 4 else (250 if hz else 500)
    if head:
        c.text(head, 160 if hz else 90, y0 - (130 if hz else 150), 40, ACC, "bold", 0.1)
    c.bar(ACC, 6, len(lines) * gap - 20, (120 if hz else 50), y0 + 6, 0.2, grow=False, alpha=0.9)
    from cine import fit as cfit
    sz = min(cfit(ln, c.w - (260 if hz else 150), sz) for ln in lines)     # 行ごとに大きさを変えない
    for k, ln in enumerate(lines):
        c.text(ln, 160 if hz else 90, y0 + k * gap, sz, WHITE, "serif", 0.4 + 0.3 * k)
    yl = y0 + len(lines) * gap + (50 if hz else 70)
    c.lower_third(who, f"出典：{d['sources'][src]}", 160 if hz else 90, min(yl, c.h - 200 if hz else c.h - 480),
                  0.6 + 0.3 * len(lines))
    c.render(out)


def sc_answer(d, dur, out, T, work, P, size):
    c = _c(size, dur, work, out)
    hz = size[0] > size[1]
    ph = _ph(P, "end", "title")
    c.bg(ph[0] if ph else None, mode="blur", dim=0.55)
    x = 100 if hz else 80
    c.chapter("03", "陣営が出した答え", x, 70 if hz else 300, 0.1)
    c.text("有馬記念へ", x, 160 if hz else 400, 170 if hz else 160, ACC, "black", 0.5, rise=50)
    items = [("ゲート練習を入念に", ""), ("追い切りを変えた", "最後は追わずに、抱えたまま（馬なり）"),
             ("1週前追い切りを見て決断", "出否は「ギリギリ」まで考えた")]
    y = 460 if hz else 700
    for k, (t, sub) in enumerate(items):
        at = 1.6 + 0.8 * k
        c.text(f"0{k + 1}", x, y, 64, ACC, "black", at)
        c.text(t, x + 120, y + 2, 60 if hz else 58, WHITE, "black", at + 0.1, maxw=c.w - x - 160)
        if sub:
            c.text(sub, x + 120, y + 82, 34 if hz else 34, SUB, "bold", at + 0.3, maxw=c.w - x - 160)
        y += 175 if hz else 230
    _src(c, "出典：スポーツ報知・中日スポーツ・東スポ競馬", hz)
    c.render(out)


def sc_nakayama(d, dur, out, T, work, P, size):
    c = _c(size, dur, work, out)
    hz = size[0] > size[1]
    ph = _ph(P, "title")
    c.bg(ph[0] if ph else None, mode="blur", dim=0.55)
    x = 100 if hz else "(w-text_w)/2"
    c.chapter("04", "舞台は中山", 100, 80 if hz else 320, 0.1, center=not hz)
    c.text("中山では", x, 200 if hz else 460, 64, WHITE, "bold", 0.3)
    c.text("2戦2勝", x, 280 if hz else 550, 220, ACC, "black", 0.6, rise=50)
    c.text("ホープフルS 1着　皐月賞 1着（レコード）", x, 540 if hz else 830, 46 if hz else 40, WHITE, "bold", 1.0, maxw=c.w - 160)
    who, text, src = Q["nakayama"]
    for k, ln in enumerate(wrap("「|" + text + "|」", 26 if hz else 11)):
        c.text(ln, x, (680 if hz else 960) + k * (90 if hz else 100), 62 if hz else 70, WHITE, "serif", 1.8 + 0.3 * k)
    _src(c, f"{who}（出典：{d['sources'][src]}／Wikipedia）", hz)
    c.render(out)


def sc_end(d, dur, out, T, work, P, size):
    c = _c(size, dur, work, out)
    hz = size[0] > size[1]
    ph = _ph(P, "end", "title")
    c.bg(ph[0] if ph else None, ph[1].get("x", 0.5) if ph else 0.5, ph[1].get("y", 0.4) if ph else 0.5, "sharp", 0.2)
    c.gradient(0.2 if hz else 0.3, 0.92)
    x = 100 if hz else "(w-text_w)/2"
    y0 = 480 if hz else 960
    c.text("有馬記念　12月27日（日）中山", x, y0, 44, ACC, "bold", 0.2)
    c.text("ダービー馬3頭が出走", x, y0 + 80, 76 if hz else 70, WHITE, "black", 0.5)
    c.text("ロブチェン　ダノンデサイル　クロワデュノール", x, y0 + 190, 44 if hz else 38, WHITE, "bold", 0.9, maxw=c.w - 160)
    c.text("2冠馬は、巻き返せるか。", x, y0 + 300, 96 if hz else 84, WHITE, "serif", 1.4, maxw=c.w - 160)
    _credit(c, ph, hz)
    c.render(out)


# ---------------------------------------------------------------- 台本
def plan_long():
    return [
        ("title", sc_title, (), "皐月賞とダービーを勝った2冠馬ロブチェン。3冠がかかった菊花賞で14着に負けました。"
                                "そこから陣営は、どんな答えを出したのか。", 6.5),
        ("record", sc_record, (), "まずはロブチェンの成績です。新馬戦、ホープフルステークスを勝って、皐月賞、ダービー、神戸新聞杯と連勝。"
                                  "負けたのは共同通信杯の3着と、菊花賞の14着だけです。", 9.0),
        ("kikka", sc_kikka, (), "菊花賞は単勝1.8倍。ところがスタートで立ち上がって出遅れ、14着。"
                                "3冠を逃した2冠馬の中で、いちばん下の着順でした。", 8.0),
        ("quote", sc_quote, ("cause", "敗因"), "杉山晴紀調教師は、敗因をこう話しています。" + said("cause"), 8.0),
        ("quote", sc_quote, ("matsuyama", "騎手"), "鞍上の松山弘平騎手も、改めてスタートの大切さを感じた、と話しました。", 5.0),
        ("quote", sc_quote, ("back", "12月3日 帰厩"), "12月3日、ロブチェンは栗東に戻ってきます。このときは、" + said("back") + "、と、まだ慎重でした。", 8.0),
        ("quote", sc_quote, ("pressure", "迷い"), "インタビューでは、" + said("pressure") + "、とも話していて、出るかどうかはぎりぎりまで考えたそうです。", 8.0),
        ("answer", sc_answer, (), "そして陣営が出した答えは、有馬記念に出走。そのために、ゲートの練習を入念に重ね、"
                                  "追い切りも変えました。いつもは最後に追うところを、今回は抱えたまま、馬なり。"
                                  "1週前の追い切りを終えて、出走を決めました。", 9.0),
        ("quote", sc_quote, ("go", "出走決定"), "杉山調教師は、" + said("go") + "、と説明しています。", 7.0),
        ("quote", sc_quote, ("train", "追い切り"), "最終追い切りのあとには、" + said("train") + "、と話しました。", 9.0),
        ("nakayama", sc_nakayama, (), "有馬記念の舞台、中山競馬場では、ホープフルステークスと皐月賞で2戦2勝。"
                                      "杉山調教師も、" + said("nakayama") + "、と自信を見せています。", 8.0),
        ("quote", sc_quote, ("again", "有馬記念へ"), "最後に、" + said("again") + "。", 6.0),
        ("end", sc_end, (), "有馬記念は12月27日、中山競馬場。ダービー馬3頭がそろうグランプリで、2冠馬は巻き返せるか。", 6.0),
    ]


def plan_short():
    return [
        ("title", sc_title, (), "菊花賞14着の2冠馬ロブチェン。陣営が出した答えは？", 3.5),
        ("kikka", sc_kikka, (), "単勝1.8倍の菊花賞、スタートで立ち上がって14着。", 4.5),
        ("answer", sc_answer, (), "答えは、有馬記念に出走。ゲート練習を重ねて、追い切りも最後は追わない馬なりに変えました。", 6.0),
        ("nakayama", sc_nakayama, (), "中山は2戦2勝。小回りの中山は向いている、と調教師。", 5.0),
        ("end", sc_end, (), "有馬記念は12月27日。2冠馬は巻き返せるか。", 3.5),
    ]


# ---------------------------------------------------------------- 組み立て
def build(d, plan, name, size, work, speak, T, P, free_bgm=None):
    lead, tail = (0.3, 0.4) if name == "short" else (0.5, 0.8)
    timed = []
    for k, (kind, fn, args, text, minimum) in enumerate(plan):
        if "人気" in text:
            raise SystemExit(f"使わない言葉が台本にある: {text}")
        v, vd = speak(text.replace("鞍上", "あんじょう"), f"{name}_{k:02d}")
        dur = max(vd + lead + tail, minimum)
        timed.append((kind, fn, args, v, dur))
        print(f"  {name} 場面{k:02d} {kind:<8}{dur:5.1f}秒  {text[:50]}")
    segs = []
    for k, (kind, fn, args, _v, dur) in enumerate(timed):
        out = work / f"{name}_{k:02d}.mp4"
        fn(d, dur, out, T, work, P, size, *args)
        segs.append(out)
    lst = work / f"{name}_concat.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in segs), encoding="utf-8")
    silent = work / f"{name}_silent.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(silent)])
    starts, t = [], 0.0
    for x in timed:
        starts.append(t)
        t += x[4]
    total = t
    i_ans = next(k for k, x in enumerate(timed) if x[0] == "answer")
    if free_bgm:      # 魔王魂の曲＋効果音ラボの効果音
        import free_audio as fa
        bgm = fa.bed(fa.maou(free_bgm), total, work / f"{name}_bgm.m4a")
    else:
        import sim_bgm as sb
        bgm = sb.make_bgm([("calm", starts[i_ans]), ("fanfare", 3.5), ("result", total - starts[i_ans] - 3.5)],
                          work / f"{name}_bgm.m4a")
    inputs = ["-i", str(silent), "-i", str(bgm)]
    chains, labels = [], []
    sfx = []
    if free_bgm:
        sw, hit = fa.selab("anime/mp3/sceneswitch1.mp3"), fa.selab("anime/mp3/text-impact1.mp3")
        sfx = [(sw, starts[k], 0.35) for k in range(1, len(timed)) if k != i_ans] + [(hit, starts[i_ans], 0.6)]
    for j, (k, x) in enumerate([(k, x) for k, x in enumerate(timed) if x[3]]):
        inputs += ["-i", str(x[3])]
        ms = int((starts[k] + lead) * 1000)
        chains.append(f"[{j + 2}:a]adelay={ms}|{ms},apad=whole_dur={total:.2f}[n{j}]")
        labels.append(f"[n{j}]")
    fx = []
    base = len(inputs) // 2
    for j, (f, at, vol) in enumerate(sfx):
        inputs += ["-i", str(f)]
        ms = int(at * 1000)
        chains.append(f"[{base + j}:a]volume={vol},adelay={ms}|{ms},apad=whole_dur={total:.2f}[s{j}]")
        fx.append(f"[s{j}]")
    if labels:
        chains.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0[nar]")
        if free_bgm:   # 本物の曲は声の間だけ下げる（ダッキング）
            chains.append("[nar]asplit=2[nar1][key]")
            chains.append("[1:a]volume=0.30[bg0]")
            chains.append("[bg0][key]sidechaincompress=threshold=0.02:ratio=6:attack=20:release=400[bgm]")
            chains.append("[nar1][bgm]" + "".join(fx) + f"amix=inputs={2 + len(fx)}:normalize=0,loudnorm=I=-15:TP=-1.5:LRA=11[aout]")
        else:
            chains.append("[1:a]volume=0.22[bgm]")
            chains.append("[nar][bgm]amix=inputs=2:normalize=0,loudnorm=I=-15:TP=-1.5:LRA=11[aout]")
    else:
        chains.append("[1:a]volume=0.3[aout]")
    script = work / f"{name}_mix.txt"
    script.write_text(";".join(chains), encoding="utf-8")
    final = SIM / f"{d['prefix']}_{name}.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex_script", str(script), "-map", "0:v",
         "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.2f}", str(final)])
    print(f"保存: {final}（{total:.1f}秒）")
    for k, x in enumerate(timed):
        run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{starts[k] + max(x[4] - 0.6, 0.1):.2f}", "-i", str(final),
             "-vframes", "1", "-q:v", "3", str(SIM / f"{d['prefix']}_{name}_frame_{k:02d}_{x[0]}.jpg")])


def thumb(d, size, P, out, T, work):
    """伸びている競馬動画のサムネの型: 黒地・馬の写真・極太の文字（数字を一番大きく）・最後に問い"""
    w, h = size
    s = Scene(w, h, 1.0, T, work)

    def big(txt, x, y, sz, color=WHITE, stroke=14, maxw=None):
        if maxw:
            sz = fit(txt, maxw, sz)
        s.texts.append(T(txt, x, y, sz, color) + f":borderw={stroke}:bordercolor=black"
                       f":shadowx={stroke // 2}:shadowy={stroke // 2}:shadowcolor=black@0.6")

    ph = P.get("title")
    s.rect(DARK, w, h, 0, 0)
    if w > h:
        if ph:
            s.photo(ph[0], 860, 1080, 1060, 0, 0.5, 0.3)
        s.texts.append(T(" 有馬記念2026 ", 60, 50, 60, WHITE, box="0xD7261E"))
        big("2冠馬が", 60, 170, 150)
        big("菊花賞14着", 60, 350, 200, YEL, stroke=16, maxw=1100)
        big("陣営の", 60, 600, 150)
        big("答えは？", 60, 780, 220, ORANGE, stroke=18, maxw=1000)
    else:
        if ph:
            s.photo(ph[0], 1080, 900, 0, 0, 0.5, 0.3)
        s.texts.append(T(" 有馬記念2026 ", "(w-text_w)/2", 60, 64, WHITE, box="0xD7261E"))
        big("2冠馬が", "(w-text_w)/2", 930, 140)
        big("菊花賞14着", "(w-text_w)/2", 1090, 190, YEL, stroke=16, maxw=1000)
        big("陣営の", "(w-text_w)/2", 1320, 140)
        big("答えは？", "(w-text_w)/2", 1480, 210, ORANGE, stroke=18, maxw=1000)
    vid = work / f"thumb_{w}.mp4"
    s.render(vid)
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.5", "-i", str(vid), "-vframes", "1", "-q:v", "2", str(out)])
    print(f"保存: {out}")


def meta(d, P):
    rec = "\n".join(f"{r['date']} {r['race']} {r['pos']}" for r in d["record"])
    src = "\n".join(f"・{v}" for v in d["sources"].values())
    desc = ("皐月賞・日本ダービーを勝った2冠馬ロブチェンは、3冠がかかった菊花賞で14着。\n"
            "陣営が出した答えは「有馬記念に出走」。ゲート練習を入念に重ね、追い切りも最後は追わない馬なりに変えて、"
            "1週前追い切りのあとで出走を決めました。\n\n"
            f"【ロブチェンの成績】\n{rec}\n\n"
            "動画内の陣営のコメントは、下の記事にある言葉をそのまま引用しています。\n"
            f"【出典】\n{src}\n")
    seen, cr = set(), []
    for c in P.values():
        if c[2]["title"] in seen:
            continue
        seen.add(c[2]["title"])
        cr.append(f"\"{c[2]['title'].removeprefix('File:')}\" by {c[2]['author']}, {c[2]['license']} {c[2]['license_url']}")
    if cr:
        desc += "\n写真出典（Wikimedia Commons）※切り抜き・文字入れなどの加工をしています\n" + "\n".join(cr) + "\n"
    desc += "\n#有馬記念 #ロブチェン #松山弘平 #競馬"
    return {"title": "菊花賞14着の2冠馬ロブチェン、陣営が出した答えは？…有馬記念へ「また強いロブチェンを」",
            "short_title": "菊花賞14着の2冠馬ロブチェン、陣営が出した答えは？ #shorts",
            "description": desc, "answer_in_video": "有馬記念に出走（ゲート練習・追い切りを馬なりに変更）"}


def main() -> None:
    d = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    no_voice = "--no-voice" in sys.argv
    work = SIM / f"work_{d['prefix']}"
    work.mkdir(parents=True, exist_ok=True)
    T = Text(work, find_font())
    P = {} if no_voice else fetch_photos(d, work)
    import os
    if os.environ.get("LOCAL_PHOTO"):      # 手元で見た目を確かめる用（写真の代わり）
        fake = {"author": "test", "license": "test", "title": "test", "license_url": ""}
        P = {k: (Path(os.environ["LOCAL_PHOTO"]), v, fake) for k, v in d["photos"].items()}
    samples = [x for x in os.environ.get("SAMPLE_BGMS", "").split(",") if x]
    if samples:      # BGM の聞き比べ用: ショートだけ曲違いで作る
        for b in samples:
            build(d, plan_short(), f"short_{b}", (1080, 1920), work, speaker(work, no_voice, "+22%"), T, P, free_bgm=b)
        return
    build(d, plan_long(), "long", (1920, 1080), work, speaker(work, no_voice), T, P)
    build(d, plan_short(), "short", (1080, 1920), work, speaker(work, no_voice, "+22%"), T, P)
    thumb(d, (1920, 1080), P, SIM / f"{d['prefix']}_thumb.jpg", T, work)
    thumb(d, (1080, 1920), P, SIM / f"{d['prefix']}_short_thumb.jpg", T, work)
    m = meta(d, P)
    for t in (m["title"], m["short_title"], m["description"]):
        if "人気" in t:
            raise SystemExit("タイトル・概要欄に使わない言葉が入っている")
    (SIM / f"{d['prefix']}_meta.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(m, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
