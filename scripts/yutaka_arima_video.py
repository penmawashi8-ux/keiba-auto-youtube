#!/usr/bin/env python3
"""「武豊の有馬記念4勝、そのうち3勝の共通点は？」の動画（横 1920×1080 とショート 1080×1920）とサムネを作る。

入力: data/story/yutaka_arima.json（Wikipedia の有馬記念の歴代優勝馬の表・各馬の記事で確かめた事実だけを書く）
出力: sim/<prefix>_long.mp4, sim/<prefix>_short.mp4, sim/<prefix>_thumb.jpg, sim/<prefix>_short_thumb.jpg,
      sim/<prefix>_meta.json, 確認用フレーム

タイトルで「共通点は？」と伏せるので、答え（3勝がラストラン）は横もショートも必ず動画の中で出す。
メイショウタバルの引退などは発表されていないので触れない。「人気」という言葉は使わない。
使い方: python scripts/yutaka_arima_video.py data/story/yutaka_arima.json [--no-voice]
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

SIM = Path("sim")
GRAY = "0x8A8A8A"
SRC = "出典：Wikipedia（有馬記念の歴代優勝馬・各馬の記事）"


def credit(s, ph, x, y, size=22, color=SUB):
    if ph:
        c = ph[2]
        cap = f"{ph[1]['caption']}　" if ph[1].get("caption") else ""
        s.text(f"{cap}Photo: {c['author'][:40]} / {c['license']}（Wikimedia Commons）", x, y, size, color)


# ---------------------------------------------------------------- 横動画
def L_title(d, dur, out, T, work, P):
    s = Scene(1920, 1080, dur, T, work)
    ph = P.get("title")
    if ph:
        s.photo(ph[0], 1920, 1080, 0, 0, ph[1].get("x", 0.5), ph[1].get("y", 0.5))
        dim(s)
    c = WHITE if ph else INK
    s.text(" 有馬記念2026 ", 100, 140, 64, WHITE, box="0xD7261E")
    s.text("武豊の有馬記念 4勝", 100, 300, 130, c, at=0.3)
    s.text("そのうち3勝に", 100, 520, 100, c, at=0.8)
    s.text("共通することは？", 100, 660, 130, YEL if ph else RED, at=1.2)
    credit(s, ph, 100, 1030, 22, WHITE if ph else SUB)
    s.render(out)


def L_list(d, dur, out, T, work, P):
    s = Scene(1920, 1080, dur, T, work)
    s.text("武豊が勝った有馬記念", 100, 60, 70, GREEN)
    for j, w in enumerate(d["wins"]):
        y = 220 + j * 170
        at = 0.4 + 0.5 * j
        s.rect("0xE8E2D5", 1720, 140, 100, y - 30)
        s.text(f"{w['year']}年", 160, y, 70, INK, at=at)
        s.text(f"第{w['kai']}回", 470, y + 10, 50, SUB, at=at)
        s.text(w["horse"], 720, y, 76, INK, at=at, maxw=900)
    s.text(SRC, 100, 1010, 28, SUB)
    s.render(out)


def L_win(d, i, dur, out, T, work, P):
    s = Scene(1920, 1080, dur, T, work)
    w = d["wins"][i]
    ph = P.get(w["horse"])
    if ph:
        s.photo(ph[0], 860, 860, 1000, 110, ph[1].get("x", 0.5), ph[1].get("y", 0.5))
    tw = 820 if ph else 1700
    s.text(f" {i + 1}勝目 ", 100, 80, 50, WHITE, box=GREEN)
    s.text(f"{w['year']}年 第{w['kai']}回", 100, 200, 64, SUB, at=0.2)
    s.text(w["horse"], 100, 300, 120, INK, at=0.4, maxw=tw)
    # 事実（Wikipedia の記事どおり）を2行まで
    fact = w["fact"]
    lines = [fact[k:k + 16] for k in range(0, len(fact), 16)][:3]
    for k, ln in enumerate(lines):
        s.text(ln, 100, 500 + k * 80, 52, INK, at=1.0 + 0.2 * k, maxw=tw)
    if w["last_run"]:
        s.text(" ラストラン ", 100, 800, 96, WHITE, at=dur - 2.6 if dur > 4 else 1.5, box=RED)
    else:
        s.text(" 翌年も出走 ", 100, 800, 80, WHITE, at=dur - 2.6 if dur > 4 else 1.5, box=GRAY)
    credit(s, ph, 1000, 990)
    s.text(SRC, 100, 1030, 24, SUB)
    s.render(out)


def L_answer(d, dur, out, T, work, P):
    s = Scene(1920, 1080, dur, T, work)
    s.text("武豊の有馬記念4勝のうち", "(w-text_w)/2", 120, 80, INK)
    s.text("3勝が", "(w-text_w)/2", 260, 110, INK, at=0.3)
    s.text(" ラストラン ", "(w-text_w)/2", 420, 200, WHITE, at=0.7, box=RED)
    for j, w in enumerate(d["wins"]):
        x = 140 + j * 430
        s.text(f"{w['year']}", f"{x}+(400-text_w)/2", 790, 48, SUB, at=1.4 + 0.2 * j)
        s.text(w["horse"], f"{x}+(400-text_w)/2", 860, 44, RED if w["last_run"] else GRAY, at=1.4 + 0.2 * j, maxw=390)
    s.text(SRC, 100, 1010, 28, SUB)
    s.render(out)


def L_tabaru(d, dur, out, T, work, P):
    s = Scene(1920, 1080, dur, T, work)
    ph = P.get("メイショウタバル")
    if ph:
        s.photo(ph[0], 760, 1080, 1160, 0, ph[1].get("x", 0.5), ph[1].get("y", 0.5))
    s.text("今年は メイショウタバル", 100, 50, 76, INK, maxw=1000)
    s.text("武豊とのコンビの成績", 100, 160, 44, SUB)
    for j, r in enumerate(d["tabaru"]):
        y = 240 + j * 92
        at = 0.4 + 0.3 * j
        win = r["pos"] == "1着"
        if j % 2 == 0:
            s.rect("0xE8E2D5", 1000, 84, 80, y - 14)
        s.text(r["date"], 100, y, 40, SUB, at=at)
        s.text(r["race"], 400, y, 46, INK, at=at, maxw=470)
        s.text(r["pos"], 900, y, 48, RED if win else INK, at=at)
    credit(s, ph, 100, 1010)
    s.text("出典：Wikipedia（メイショウタバル 競走成績）", 100, 1045, 22, SUB)
    s.render(out)


def L_end(d, dur, out, T, work, P):
    s = Scene(1920, 1080, dur, T, work)
    ph = P.get("end") or P.get("メイショウタバル")
    if ph:
        s.photo(ph[0], 1920, 1080, 0, 0, ph[1].get("x", 0.5), ph[1].get("y", 0.5))
        dim(s)
    c = WHITE if ph else INK
    s.text("有馬記念2026　12月27日（日）中山", 100, 200, 64, c)
    s.text("武豊 × メイショウタバル", 100, 360, 120, YEL if ph else RED, at=0.4, maxw=1700)
    s.text("有馬記念 5勝目なるか", 100, 560, 100, c, at=1.0)
    credit(s, ph, 100, 1030, 22, WHITE if ph else SUB)
    s.render(out)


# ---------------------------------------------------------------- ショート
def S_title(d, dur, out, T, work, P):
    s = Scene(1080, 1920, dur, T, work)
    ph = P.get("title")
    if ph:
        s.photo(ph[0], 1080, 1920, 0, 0, ph[1].get("short_x", ph[1].get("x", 0.5)), 0.5)
        dim(s)
    c = WHITE if ph else INK
    s.text(" 有馬記念2026 ", "(w-text_w)/2", 400, 76, WHITE, box="0xD7261E")
    s.text("武豊の有馬記念4勝", "(w-text_w)/2", 600, 100, c, at=0.2, maxw=980)
    s.text("3勝に共通するのは", "(w-text_w)/2", 860, 86, c, at=0.5, maxw=980)
    s.text("何？", "(w-text_w)/2", 990, 200, YEL if ph else RED, at=0.8)
    s.render(out)


def S_list(d, dur, out, T, work, P):
    s = Scene(1080, 1920, dur, T, work)
    s.text("武豊が勝った有馬記念", "(w-text_w)/2", 300, 72, GREEN)
    n = len(d["wins"])
    for j, w in enumerate(d["wins"]):
        y = 480 + j * 270
        at = 0.3 + 1.1 * j
        s.rect("0xE8E2D5", 980, 240, 50, y - 20)
        s.text(f"{w['year']}年", 90, y, 56, SUB, at=at)
        s.text(w["horse"], 90, y + 80, 80, INK, at=at, maxw=640)
        lab, col = (" ラストラン ", RED) if w["last_run"] else (" 翌年も出走 ", GRAY)
        s.text(lab, "w-text_w-90", y + 20, 50, WHITE, at=at + 0.6, box=col)
    s.text("出典：Wikipedia", "(w-text_w)/2", 480 + n * 270 + 20, 34, SUB)
    s.render(out)


def S_answer(d, dur, out, T, work, P):
    s = Scene(1080, 1920, dur, T, work)
    s.text("4勝のうち3勝が", "(w-text_w)/2", 600, 96, INK)
    s.text(" ラストラン ", "(w-text_w)/2", 780, 150, WHITE, at=0.4, box=RED)
    s.text("引退レースで勝っていた", "(w-text_w)/2", 1040, 70, INK, at=1.0, maxw=980)
    s.render(out)


def S_end(d, dur, out, T, work, P):
    s = Scene(1080, 1920, dur, T, work)
    ph = P.get("メイショウタバル")
    if ph:
        s.photo(ph[0], 1080, 1920, 0, 0, ph[1].get("short_x", ph[1].get("x", 0.5)), 0.5)
        dim(s)
    c = WHITE if ph else INK
    s.text("今年の相棒は", "(w-text_w)/2", 420, 80, c)
    s.text("メイショウタバル", "(w-text_w)/2", 540, 120, YEL if ph else RED, at=0.3, maxw=980)
    s.text("宝塚記念 連覇", "(w-text_w)/2", 760, 80, c, at=0.8)
    s.text("有馬記念 5勝目なるか", "(w-text_w)/2", 1300, 84, c, at=1.4, maxw=980)
    s.text("コンビの全成績は本編で", "(w-text_w)/2", 1480, 60, c, at=1.8, maxw=980)
    credit(s, ph, 60, 1860, 22, WHITE if ph else SUB)
    s.render(out)


# ---------------------------------------------------------------- 台本
def plan_long(d):
    w = d["wins"]
    n_last = sum(x["last_run"] for x in w)
    p = [("title", L_title, (),
          f"武豊が有馬記念で挙げた勝利は、{len(w)}勝。実はそのうち{n_last}勝に、ある共通点があります。"
          "今年メイショウタバルで挑む前に、振り返ってみます。", 6.0),
         ("list", L_list, (),
          "武豊が勝った有馬記念は、" + "、".join(f"{x['year']}年の{x['horse']}" for x in w) + "です。", 0.4 + 0.5 * len(w) + 2.5)]
    for i, x in enumerate(w):
        p.append(("win", L_win, (i,), x["say"] + ("これが、ラストランでした。" if x["last_run"] else ""), 7.0))
    p.append(("answer", L_answer, (),
              f"そう、{len(w)}勝のうち{n_last}勝は、その馬のラストラン。引退レースでの勝利でした。", 5.0))
    t = d["tabaru"]
    p.append(("tabaru", L_tabaru, (),
              "そして今年、武豊が乗るのはメイショウタバル。コンビを組んでから、宝塚記念を2年続けて勝ちました。"
              "去年の有馬記念は13着。今年は凱旋門賞、ジャパンカップを走って、有馬記念に向かいます。", 0.4 + 0.3 * len(t) + 3.0))
    p.append(("end", L_end, (),
              "有馬記念は12月27日、中山競馬場。武豊とメイショウタバルで、有馬記念5勝目なるか。", 5.0))
    return p


def plan_short(d):
    w = d["wins"]
    return [("title", S_title, (), "武豊の有馬記念4勝。そのうち3勝に共通するのは、何？", 3.0),
            ("list", S_list, (),
             "、".join(f"{x['year']}年{x['horse']}" for x in w) + "。", 0.3 + 1.1 * len(w) + 1.0),
            ("answer", S_answer, (), "答えは、ラストラン。4勝のうち3勝が、引退レースでの勝利でした。", 3.5),
            ("end", S_end, (), "今年の相棒はメイショウタバル。宝塚記念を連覇したコンビで、5勝目なるか。", 4.0)]


# ---------------------------------------------------------------- 組み立て
def build(d, plan, name, work, speak, T, P):
    lead, tail = (0.3, 0.4) if name == "short" else (0.5, 0.8)
    timed = []
    for k, (kind, fn, args, text, minimum) in enumerate(plan):
        v, vd = speak(text, f"{name}_{k:02d}")
        dur = max(vd + lead + tail, minimum)
        timed.append((kind, fn, args, v, dur))
        print(f"  {name} 場面{k:02d} {kind:<8}{dur:5.1f}秒  {text[:50]}")
    segs = []
    for k, (kind, fn, args, _v, dur) in enumerate(timed):
        out = work / f"{name}_{k:02d}.mp4"
        if fn is L_win:
            L_win(d, args[0], dur, out, T, work, P)
        else:
            fn(d, dur, out, T, work, P)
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
    """名前を大きく、黄色の帯に2行（黒＝何の話、赤＝答えを伏せた問い）。背景はメイショウタバルの写真"""
    w, h = size
    s = Scene(w, h, 1.0, T, work)
    ph = P.get("thumb") or P.get("メイショウタバル")
    if ph:
        s.photo(ph[0], w, h, 0, 0, ph[1].get("sthumb_x" if h > w else "thumb_x", ph[1].get("x", 0.5)), ph[1].get("thumb_y", ph[1].get("y", 0.5)))

    def big(txt, x, y, size, color=WHITE, stroke=12, maxw=None):
        if maxw:
            size = fit(txt, maxw, size)
        s.texts.append(T(txt, x, y, size, color) + f":borderw={stroke}:bordercolor=black"
                       f":shadowx={stroke // 2}:shadowy={stroke // 2}:shadowcolor=black@0.6")

    if w > h:
        # 「まさか」のような煽りタグはやめ、名前を一番大きく（12/22 ユーザー指摘）
        s.texts.append(T(" 有馬記念2026 ", 60, 50, 64, WHITE, box="0xD7261E"))
        big("武豊", 60, 150, 250, stroke=16)
        big("メイショウタバルで挑む", 60, 440, 76, maxw=1100)
        s.rect(YEL, 1920, 400, 0, 640)
        s.texts.append(T("武豊の有馬記念4勝", 70, 665, fit("武豊の有馬記念4勝", 1500, 130), INK))
        s.texts.append(T("3勝の共通点は？", 70, 815, 160, "0xD7261E"))
    else:
        s.texts.append(T(" 有馬記念2026 ", "(w-text_w)/2", 150, 72, WHITE, box="0xD7261E"))
        big("武豊", "(w-text_w)/2", 290, 300, stroke=18)
        big("メイショウタバルで挑む", "(w-text_w)/2", 660, 84, maxw=1000)
        s.rect(YEL, 1080, 520, 0, 1220)
        s.texts.append(T("武豊の有馬記念4勝", "(w-text_w)/2", 1270, fit("武豊の有馬記念4勝", 980, 110), INK))
        s.texts.append(T("3勝の共通点は？", "(w-text_w)/2", 1430, fit("3勝の共通点は？", 1000, 150), "0xD7261E"))
    vid = work / f"thumb_{w}.mp4"
    s.render(vid)
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.5", "-i", str(vid), "-vframes", "1", "-q:v", "2", str(out)])
    print(f"保存: {out}")


def fetch_photos(cfg, work):
    import sim_thumbnail as st
    got = {}
    for key, ph in cfg.get("photos", {}).items():
        info = None
        for f in ph.get("files") or [ph["file"]]:      # 先に書いた写真から順に、使えるものを使う
            t = f if f.startswith("File:") else "File:" + f
            info = st.file_infos([t])
            if info:
                break
            print(f"[警告] 写真が使えない（ライセンス外か削除）: {t}")
        if not info:
            continue
        p = work / f"photo_{len(got)}.jpg"
        if st.download(info[0]["url"], p):
            got[key] = (p, ph, info[0])
    return got


def meta(d, P):
    w = d["wins"]
    wins = "\n".join(f"{x['year']}年 第{x['kai']}回 {x['horse']}（{'ラストラン' if x['last_run'] else '翌年も出走'}）" for x in w)
    tab = "\n".join(f"{r['date']} {r['race']} {r['pos']}" for r in d["tabaru"])
    desc = (f"武豊が有馬記念で挙げた{len(w)}勝のうち、{sum(x['last_run'] for x in w)}勝はその馬のラストラン（引退レース）でした。\n"
            "今年（2026年12月27日）はメイショウタバルで有馬記念に挑みます。\n\n"
            f"【武豊の有馬記念の勝利】\n{wins}\n\n【武豊×メイショウタバルの成績】\n{tab}\n\n"
            "出典：Wikipedia（有馬記念の歴代優勝馬・オグリキャップ・ディープインパクト・キタサンブラック・ドウデュース・メイショウタバルの記事）\n")
    seen = set()
    cr = []
    for k, c in P.items():
        if c[2]["title"] in seen:
            continue
        seen.add(c[2]["title"])
        cr.append(f"\"{c[2]['title'].removeprefix('File:')}\" by {c[2]['author']}, {c[2]['license']} {c[2]['license_url']}")
    if cr:
        desc += "\n写真出典（Wikimedia Commons）※切り抜き・文字入れなどの加工をしています\n" + "\n".join(cr) + "\n"
    desc += "\n#有馬記念 #武豊 #メイショウタバル #競馬"
    return {"title": "武豊の有馬記念4勝、そのうち3勝の共通点は？…今年はメイショウタバルで挑む",
            "short_title": "武豊の有馬記念4勝、3勝に共通するのは何？ #shorts",
            "description": desc, "answer_in_video": "3勝がラストラン（引退レース）"}


def main() -> None:
    cfg = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    no_voice = "--no-voice" in sys.argv
    d = cfg
    work = SIM / f"work_{d['prefix']}"
    work.mkdir(parents=True, exist_ok=True)
    T = Text(work, find_font())
    P = {} if no_voice else fetch_photos(cfg, work)
    pl, ps = plan_long(d), plan_short(d)
    for plan in (pl, ps):
        if "ラストラン" not in "".join(x[3] for x in plan if x[0] == "answer"):
            raise SystemExit("答え（ラストラン）が動画で発表されていない")
    build(d, pl, "long", work, speaker(work, no_voice), T, P)
    build(d, ps, "short", work, speaker(work, no_voice, "+22%"), T, P)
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
