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
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from race_trend_video import GREEN, INK, RED, SUB, WHITE, Scene, speaker  # noqa: E402
from seat_odds_video import YEL, dim  # noqa: E402
from sire_ranking_video import Text, fit, run  # noqa: E402
from sim_dream_race import find_font  # noqa: E402
from yutaka_arima_video import fetch_photos  # noqa: E402

SIM = Path("sim")
DARK = "0x101010"
ORANGE = "0xFF3B30"

# 記事にあるとおりの言葉（出典キーは json の sources）
Q = {
    "cause": ("杉山晴紀 調教師", "（敗因は）大きく言えばスタートに尽きると思う。あとは距離も。両方ですね。"
              "後手で、なかなかリカバリーできないまま、競馬が終わってしまった", "hochi_int"),
    "matsuyama": ("松山弘平 騎手", "改めてスタートの大切さを感じた", "chunichi"),
    "back": ("杉山晴紀 調教師", "菊花賞があれだけ負けているので課題も多いですし、"
             "課題をクリアした先に有馬記念が見えてくれば", "hochi_back"),
    "pressure": ("杉山晴紀 調教師", "２回続けて惨敗はできないなという変なプレッシャーを感じています", "hochi_int"),
    "go": ("杉山晴紀 調教師", "一番負荷のかかる１週前追い切りを終えて、今日乗り出しても問題なかったので出走させます", "hochi_go"),
    "gate": ("杉山晴紀 調教師", "前走でゲートを変な出方をしたので中間は入念に練習をしている", "tospo"),
    "train": ("杉山晴紀 調教師", "菊花賞（14着）の敗戦を踏まえ、調教も少しアレンジして変えています。"
              "いつもはラストで伸ばして（追って）いたけど今日は抱えたまま（馬なり）という指示", "chunichi"),
    "nakayama": ("杉山晴紀 調教師", "競馬が上手なタイプの馬。小回りの中山は向いている", "netkeiba"),
    "again": ("杉山晴紀 調教師", "当然、勝ちたいとは思いますけど、また強いロブチェンの走りをお見せできるかどうか", "hochi_int"),
}


def wrap(s: str, n: int) -> list[str]:
    """句読点のあとで切りやすくしながら n 文字ずつ"""
    out, cur = [], ""
    for ch in s:
        cur += ch
        if len(cur) >= n or (ch in "。、" and len(cur) >= n * 0.6):
            out.append(cur)
            cur = ""
    if cur:
        out.append(cur)
    for i in range(1, len(out)):          # 行頭に句読点・閉じかっこが来ないように前の行へ
        while out[i] and out[i][0] in "。、」）":
            out[i - 1] += out[i][0]
            out[i] = out[i][1:]
    return [x for x in out if x]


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
def sc_title(d, dur, out, T, work, P, size):
    w, h = size
    s = Scene(w, h, dur, T, work)
    ph = P.get("title")
    bg_photo(s, ph, w, h)
    hz = w > h
    x = 100 if hz else "(w-text_w)/2"
    s.text(" 有馬記念2026 ", x, 120 if hz else 380, 64, WHITE, box="0xD7261E")
    s.text("2冠馬ロブチェン", x, 270 if hz else 560, 120 if hz else 110, WHITE, at=0.2, maxw=w - 160)
    s.text("菊花賞 14着から", x, 450 if hz else 760, 110 if hz else 100, WHITE, at=0.6, maxw=w - 160)
    s.text("陣営が出した答えは？", x, 640 if hz else 960, 120 if hz else 96, YEL, at=1.0, maxw=w - 160)
    credit(s, ph, 60, h - 50, 22, WHITE)
    s.render(out)


def sc_record(d, dur, out, T, work, P, size):
    w, h = size
    s = Scene(w, h, dur, T, work)
    hz = w > h
    ph = P.get("paddock")
    if ph and hz:
        s.photo(ph[0], 700, 1080, 1220, 0, ph[1].get("x", 0.5), ph[1].get("y", 0.5))
    s.text("ロブチェンの全成績", 80 if hz else "(w-text_w)/2", 60 if hz else 260, 70, GREEN)
    rows = d["record"]
    top, gap = (200, 110) if hz else (420, 150)
    for j, r in enumerate(rows):
        y = top + j * gap
        at = 0.4 + 0.35 * j
        bad = r["pos"] == "14着"
        if j % 2 == 0:
            s.rect("0xE8E2D5", (1100 if hz else 1000), gap - 16, 60 if hz else 40, y - 14)
        s.text(r["date"], 90 if hz else 70, y + 8, 40 if hz else 38, SUB, at=at)
        s.text(r["race"], 380 if hz else 320, y, 50 if hz else 48, INK, at=at, maxw=520 if hz else 540)
        s.text(r["pos"], 960 if hz else 890, y, 56, RED if bad else (GREEN if r["pos"] == "1着" else INK), at=at)
    if ph and hz:
        credit(s, ph, 1220, 1040, 18)
    s.text("出典：Wikipedia「ロブチェン」", 80 if hz else 60, h - 60 if hz else h - 330, 26, SUB)
    s.render(out)


def sc_kikka(d, dur, out, T, work, P, size):
    w, h = size
    s = Scene(w, h, dur, T, work)
    s.rect(DARK, w, h, 0, 0)
    hz = w > h
    x = 100 if hz else "(w-text_w)/2"
    s.text("10月 菊花賞", x, 90 if hz else 340, 70, WHITE)
    s.text("単勝 1.8倍", x, 220 if hz else 480, 90, WHITE, at=0.4)
    s.text("スタートで立ち上がって 出遅れ", x, 380 if hz else 640, 64 if hz else 56, WHITE, at=1.2, maxw=w - 160)
    s.text("14着", x, 520 if hz else 800, 300 if hz else 280, ORANGE, at=2.2)
    s.text("3冠を逃した2冠馬で いちばん下の着順", x, 880 if hz else 1150, 54 if hz else 48, YEL, at=3.0, maxw=w - 160)
    s.text("出典：Wikipedia「ロブチェン」", 80 if hz else 60, h - 60 if hz else h - 330, 26, "0x9A9A9A")
    s.render(out)


def sc_quote(d, dur, out, T, work, P, size, key, head=None):
    w, h = size
    s = Scene(w, h, dur, T, work)
    hz = w > h
    who, text, src = Q[key]
    if head:
        s.text(f" {head} ", 100 if hz else "(w-text_w)/2", 80 if hz else 300, 56, WHITE, box=GREEN)
    s.text(who, 100 if hz else "(w-text_w)/2", 190 if hz else 420, 52, SUB, at=0.2)
    n, sz, gap = (20, 72, 108) if hz else (12, 74, 112)
    lines = wrap("「" + text + "」", n)
    y = (300 if hz else 560) if len(lines) <= 5 else (280 if hz else 520)
    for k, ln in enumerate(lines):
        s.text(ln, 100 if hz else 80, y + k * gap, sz, INK, at=0.4 + 0.25 * k, maxw=w - 180)
    s.text(f"出典：{d['sources'][src]}", 100 if hz else 60, h - 60 if hz else h - 330, 26 if hz else 24, SUB, maxw=w - 120)
    s.render(out)


def sc_answer(d, dur, out, T, work, P, size):
    w, h = size
    s = Scene(w, h, dur, T, work)
    hz = w > h
    x = 100 if hz else "(w-text_w)/2"
    s.text("陣営が出した答え", x, 70 if hz else 300, 80, GREEN)
    s.text(" 有馬記念に出走 ", x, 200 if hz else 450, 130 if hz else 110, WHITE, at=0.5, box=RED)
    if hz:
        items = ["① ゲートの練習を入念に", "② 追い切りを変えた（最後は追わずに馬なり）", "③ 1週前追い切りを見てから出走を決めた"]
    else:
        items = ["① ゲート練習を入念に", "② 追い切りは", "　 最後まで馬なりに", "③ 1週前追い切りを見て", "　 出走を決めた"]
    for k, t in enumerate(items):
        s.text(t, 100 if hz else 70, (500 if hz else 720) + k * (130 if hz else 120), 60 if hz else 66, INK,
               at=1.5 + 0.6 * k, maxw=w - 140)
    s.text("出典：スポーツ報知・中日スポーツ・東スポ競馬", 100 if hz else 60, h - 60 if hz else h - 330, 26, SUB)
    s.render(out)


def sc_nakayama(d, dur, out, T, work, P, size):
    w, h = size
    s = Scene(w, h, dur, T, work)
    hz = w > h
    x = 100 if hz else "(w-text_w)/2"
    s.text("有馬記念は 中山競馬場", x, 80 if hz else 320, 70, GREEN)
    s.text("中山では", x, 220 if hz else 480, 80, INK, at=0.3)
    s.text("2戦2勝", x, 330 if hz else 600, 200, RED, at=0.6)
    s.text("ホープフルS 1着 ／ 皐月賞 1着（レコード）", x, 580 if hz else 860, 54 if hz else 44, INK, at=1.0, maxw=w - 160)
    who, text, src = Q["nakayama"]
    for k, ln in enumerate(wrap("「" + text + "」", 26 if hz else 11)):
        s.text(ln, x, (720 if hz else 1000) + k * 90, 64 if hz else 76, at=1.8 + 0.3 * k, maxw=w - 160)
    s.text(f"{who}（出典：{d['sources'][src]}／Wikipedia）", 100 if hz else 60, h - 60 if hz else h - 330, 24, SUB, maxw=w - 120)
    s.render(out)


def sc_end(d, dur, out, T, work, P, size):
    w, h = size
    s = Scene(w, h, dur, T, work)
    ph = P.get("end") or P.get("title")
    bg_photo(s, ph, w, h)
    hz = w > h
    x = 100 if hz else "(w-text_w)/2"
    s.text("有馬記念　12月27日（日）中山", x, 160 if hz else 420, 60 if hz else 54, WHITE, maxw=w - 160)
    s.text("ダービー馬 3頭が出走", x, 300 if hz else 560, 80 if hz else 70, WHITE, at=0.4, maxw=w - 160)
    s.text("ロブチェン　ダノンデサイル　クロワデュノール", x, 440 if hz else 700, 54 if hz else 44, WHITE, at=0.8, maxw=w - 160)
    s.text("2冠馬の巻き返しなるか", x, 620 if hz else 900, 110 if hz else 90, YEL, at=1.3, maxw=w - 160)
    credit(s, ph, 60, h - 50, 22, WHITE)
    s.render(out)


# ---------------------------------------------------------------- 台本
def plan_long():
    return [
        ("title", sc_title, (), "皐月賞とダービーを勝った2冠馬ロブチェン。3冠がかかった菊花賞で14着に負けました。"
                                "そこから陣営は、どんな答えを出したのか。", 6.5),
        ("record", sc_record, (), "まずはロブチェンの成績です。新馬戦、ホープフルステークスを勝って、皐月賞、ダービー、神戸新聞杯と連勝。"
                                  "負けたのは共同通信杯の3着と、菊花賞の14着だけです。", 9.0),
        ("kikka", sc_kikka, (), "菊花賞は単勝1.8倍。ところがスタートで立ち上がって出遅れ、14着。"
                                "3冠を逃した2冠馬の中で、いちばん下の着順でした。", 8.0),
        ("quote", sc_quote, ("cause", "敗因"), "杉山晴紀調教師は、敗因をこう話しています。" + Q["cause"][1], 8.0),
        ("quote", sc_quote, ("matsuyama", "騎手"), "鞍上の松山弘平騎手も、改めてスタートの大切さを感じた、と話しました。", 5.0),
        ("quote", sc_quote, ("back", "12月3日 帰厩"), "12月3日、ロブチェンは栗東に戻ってきます。このときは、" + Q["back"][1] + "、と、まだ慎重でした。", 8.0),
        ("quote", sc_quote, ("pressure", "迷い"), "インタビューでは、" + Q["pressure"][1] + "、とも話していて、出るかどうかはぎりぎりまで考えたそうです。", 8.0),
        ("answer", sc_answer, (), "そして陣営が出した答えは、有馬記念に出走。そのために、ゲートの練習を入念に重ね、"
                                  "追い切りも変えました。いつもは最後に追うところを、今回は抱えたまま、馬なり。"
                                  "1週前の追い切りを終えて、出走を決めました。", 9.0),
        ("quote", sc_quote, ("go", "出走決定"), "杉山調教師は、" + Q["go"][1] + "、と説明しています。", 7.0),
        ("quote", sc_quote, ("train", "追い切り"), "最終追い切りのあとには、" + Q["train"][1] + "、と話しました。", 9.0),
        ("nakayama", sc_nakayama, (), "有馬記念の舞台、中山競馬場では、ホープフルステークスと皐月賞で2戦2勝。"
                                      "杉山調教師も、" + Q["nakayama"][1] + "、と自信を見せています。", 8.0),
        ("quote", sc_quote, ("again", "有馬記念へ"), "最後に、" + Q["again"][1] + "。", 6.0),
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
def build(d, plan, name, size, work, speak, T, P):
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
    import sim_bgm as sb
    i_ans = next(k for k, x in enumerate(timed) if x[0] == "answer")
    bgm = sb.make_bgm([("calm", starts[i_ans]), ("fanfare", 3.5), ("result", total - starts[i_ans] - 3.5)],
                      work / f"{name}_bgm.m4a")
    inputs = ["-i", str(silent), "-i", str(bgm)]
    chains, labels = [], []
    for j, (k, x) in enumerate([(k, x) for k, x in enumerate(timed) if x[3]]):
        inputs += ["-i", str(x[3])]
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
