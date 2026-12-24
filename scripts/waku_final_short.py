#!/usr/bin/env python3
"""「枠順確定。過去10年の勝ち馬の条件を全部満たしたのは？」のショート（1080×1920）とサムネを作る。

入力: data/story/arima_final.json（条件ごとの過去10年の数字・枠順・残った馬・写真。make_arima_final.py が書く。手で数字を書かない）
答え（残った馬の名前）は必ず動画の中で発表する。「人気」という言葉は使わない。
使い方: python scripts/waku_final_short.py data/story/arima_final.json [--no-voice]
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from cine import ACC, RED, SUB, WHITE, Cine, F  # noqa: E402
from lovcen_arima_video import DARK, ORANGE, _credit, build  # noqa: E402
from race_trend_video import Scene, speaker  # noqa: E402
from seat_odds_video import YEL  # noqa: E402
from sire_ranking_video import Text, fit, run  # noqa: E402
from yutaka_arima_video import fetch_photos  # noqa: E402

SIM = Path("sim")
SIZE = (1080, 1920)
CX = "(w-text_w)/2"
WAKU = ["0xF2F2F2", "0x3C3C3C", "0xD8282F", "0x2A6FD6", "0xF2C318", "0x2E9B4F", "0xF08A24", "0xEE8FB0"]
WAKU_FG = ["0x111111", "0xFFFFFF", "0xFFFFFF", "0xFFFFFF", "0x111111", "0xFFFFFF", "0x111111", "0x111111"]


def cine(dur, work, out):
    return Cine(*SIZE, dur, work, out.stem)


def sc_title(d, dur, out, T, work, P, size):
    c = cine(dur, work, out)
    ph = P.get("title")
    if ph:
        c.bg(ph[0], ph[1].get("x", 0.5), ph[1].get("y", 0.5), "sharp", 0.16)
    c.gradient(0.3, 0.94)
    c.text(f"{d['race_name']}{d['year']}　枠順確定", CX, 960, 56, ACC, "bold", 0.0)
    c.text(f"過去{d['n_years']}年の勝ち馬が", CX, 1060, 84, WHITE, "black", 0.1)
    c.text("全員満たした条件", CX, 1170, 112, WHITE, "black", 0.2, maxw=980)
    c.text(f"{d['n_current']}頭で、残ったのは？", CX, 1340, 92, ACC, "serif", 0.7, maxw=980)
    _credit(c, ph, False)
    c.render(out)


def sc_conds(d, dur, out, T, work, P, size):
    c = cine(dur, work, out)
    ph = P.get("title")
    c.bg(ph[0] if ph else None, mode="blur", dim=0.55)
    c.text(f"{d['past'][0]['year']}〜{d['past'][-1]['year']}年の勝ち馬10頭が全員該当", CX, 270, 44, ACC, "bold", 0.0, maxw=960)
    n, y = len(d["conditions"]) - 1, 380
    step = (dur - 1.6) / n
    for k, x in enumerate(d["conditions"][:-1]):
        at = 0.3 + step * k
        c.text(f"0{k + 1}", 80, y + 6, 60, ACC, "black", at)
        c.text(x["label"], 190, y, 72, WHITE, "black", at + 0.05, maxw=820)
        c.text(f"当てはまらない馬は {x['uns_n']}頭走って0勝", 192, y + 96, 38, SUB, "bold", at + 0.2, maxw=490)
        c.text(f"残り{len(x['alive_now'])}頭", "w-text_w-80", y + 84, 64, ACC, "black", at + 0.35)
        c.bar("0x55524B", 920, 2, 80, y + 190, at, grow=True)
        y += 250
    c.render(out)


def sc_waku(d, dur, out, T, work, P, size):
    c = cine(dur, work, out)
    x = d["conditions"][-1]
    ph = P.get("title")
    c.bg(ph[0] if ph else None, mode="blur", dim=0.55)
    c.text("最後の条件は「枠」", CX, 330, 76, WHITE, "serif", 0.0)
    c.text("7枠・8枠", CX, 470, 190, ACC, "black", 0.3, rise=50)
    c.text(f"過去{d['n_years']}年 {x['uns_n']}頭", CX, 740, 84, WHITE, "black", 0.9)
    c.text(f"{x['uns_win']}勝", CX, 860, 260, RED, "black", 1.3, rise=50)
    y = 1250
    for k, h in enumerate(x["out_info"]):
        c.text(f"{h['horse']}　{h['waku']}枠{h['umaban']}番", CX, y + 110 * k, 70, WHITE, "black", 2.6 + 0.4 * k, maxw=960)
    c.text("ここで外れた", CX, y + 110 * len(x["out_info"]) + 10, 56, RED, "bold", 3.2)
    c.render(out)


def sc_count(d, dur, out, T, work, P, size):
    c = cine(dur, work, out)
    ph = P.get("title")
    c.bg(ph[0] if ph else None, mode="blur", dim=0.6)
    c.text("5つ全部を満たしたのは", CX, 640, 84, WHITE, "black", 0.0, maxw=980)
    c.text(f"{len(d['survivors'])}頭", CX, 780, 340, ACC, "black", 0.4, rise=60)
    c.render(out)


def sc_horse(d, dur, out, T, work, P, size, j):
    c = cine(dur, work, out)
    h = d["survivors"][j]
    ph = P.get(h["horse"])
    if ph:
        c.bg(ph[0], ph[1].get("x", 0.5), ph[1].get("y", 0.5), "sharp", 0.08)
    c.gradient(0.42, 0.95)
    w = h["waku"]
    c.text(f" {w}枠{h['umaban']}番 ", 80, 1010, 60, WAKU_FG[w - 1], "black", 0.1, box=WAKU[w - 1], shadow=False)
    c.text(h["horse"], 76, 1120, 130, WHITE, "black", 0.25, maxw=940, rise=40)
    c.bar(ACC, 220, 5, 80, 1290, 0.5)
    c.text(f"{h['sex']}{h['age']}　{h['jockey']}", 80, 1320, 54, WHITE, "bold", 0.6)
    c.text(f"前走 {h['prev']} {h['prev_pos']}着", 80, 1400, 54, WHITE, "bold", 0.8, maxw=940)
    _credit(c, ph, False)
    c.render(out)


def sc_end(d, dur, out, T, work, P, size):
    c = cine(dur, work, out)
    ph = P.get("title")
    c.bg(ph[0] if ph else None, mode="blur", dim=0.55)
    c.text("全部満たしたのは", CX, 400, 72, WHITE, "serif", 0.0)
    for k, h in enumerate(d["survivors"]):
        c.text(h["horse"], CX, 540 + 170 * k, 112, ACC, "black", 0.2 + 0.25 * k, maxw=960)
    y = 540 + 170 * len(d["survivors"]) + 60
    c.text("あなたの本命は、残ってる？", CX, y, 68, WHITE, "black", 1.2, maxw=960)
    c.text(f"{d['race_name']}　{d['when']}", CX, y + 120, 44, SUB, "bold", 1.4, maxw=960)
    c.text("過去の傾向で、結果を約束するものではありません", CX, y + 200, 32, SUB, "bold", 1.5, maxw=960)
    c.render(out)


def plan(d):
    cs = d["conditions"]
    x = cs[-1]
    n = len(d["survivors"])
    outs = "、".join(f"{h['horse']}" for h in x["out_info"])
    o0 = x["out_info"][0]
    p = [("title", sc_title, (), f"有馬記念、枠順確定。過去{d['n_years']}年の勝ち馬が、全員満たした条件。"
                                 f"{d['n_current']}頭に当てはめて、残ったのは？", 4.0),
         ("conds", sc_conds, (), "".join(f"{c['say']}、残り{len(c['alive_now'])}頭。" for c in cs[:-1]), 9.0),
         ("waku", sc_waku, (), f"最後は枠です。7枠と8枠は、過去{d['n_years']}年で{x['uns_n']}頭走って、勝ち馬ゼロ。"
                               f"{outs}が{o0['waku']}枠{o0['umaban']}番に入り、ここで外れました。", 6.0),
         ("answer", sc_count, (), f"5つ全部を満たしたのは、{n}頭。", 2.2)]
    for j, h in enumerate(d["survivors"]):
        p.append((f"horse{j + 1}", sc_horse, (j,), f"{h['waku']}枠{h['umaban']}番、{h['horse']}。"
                                                 f"前走は{h['prev']}、{h['prev_pos']}着。", 3.6))
    p.append(("end", sc_end, (), "あなたの本命は、残っていましたか？", 4.0))
    return p


def thumb(d, P, out, T, work):
    w, h = SIZE
    s = Scene(w, h, 1.0, T, work)

    def big(txt, y, sz, color=WHITE, stroke=16):
        sz = fit(txt, 1000, sz)
        s.texts.append(T(txt, CX, y, sz, color) + f":borderw={stroke}:bordercolor=black"
                       f":shadowx=8:shadowy=8:shadowcolor=black@0.6")
    ph = P.get("title")
    s.rect(DARK, w, h, 0, 0)
    if ph:
        s.photo(ph[0], 1080, 960, 0, 0, ph[1].get("x", 0.5), ph[1].get("y", 0.5))
    s.texts.append(T(" 有馬記念 枠順確定 ", CX, 90, 72, WHITE, box="0xD7261E"))
    big(f"{d['n_current']}頭 → {len(d['survivors'])}頭", 900, 220, YEL, 20)
    big("過去10年の", 1180, 130)
    big("勝ち馬の条件", 1330, 150)
    big("残ったのは？", 1510, 180, ORANGE, 18)
    vid = work / "thumb.mp4"
    s.render(vid)
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.5", "-i", str(vid), "-vframes", "1", "-q:v", "2", str(out)])


def meta(d, P):
    cs = d["conditions"]
    desc = (f"{d['race_name']}（{d['when']}）の枠順が確定。過去{d['n_years']}年（{d['past'][0]['year']}〜{d['past'][-1]['year']}年）の"
            f"勝ち馬が全員満たした5つの条件を、出走{d['n_current']}頭に当てはめました。\n\n"
            + "\n".join(f"条件{i}：{c['label']}（満たさなかった馬は{c['uns_n']}頭で0勝）→ 残り{len(c['alive_now'])}頭"
                        for i, c in enumerate(cs, 1))
            + "\n\n答えは動画の中で。過去の傾向をまとめたもので、結果を約束するものではありません。\n"
              "データ：netkeiba・JRA公式の出馬表をもとに集計\n音楽：魔王魂／効果音：効果音ラボ\n")
    seen, cr = set(), []
    for c in P.values():
        if c[2]["title"] not in seen:
            seen.add(c[2]["title"])
            cr.append(f"\"{c[2]['title'].removeprefix('File:')}\" by {c[2]['author']}, {c[2]['license']} {c[2]['license_url']}")
    if cr:
        desc += "\n写真出典（Wikimedia Commons）※切り抜き・文字入れなどの加工をしています\n" + "\n".join(cr) + "\n"
    desc += "\n#有馬記念 #競馬 #枠順確定 #shorts"
    return {"short_title": f"有馬記念2026 枠順確定…過去10年の勝ち馬の条件を全部満たしたのは？ #shorts",
            "description": desc, "answer_in_video": [h["horse"] for h in d["survivors"]]}


def main():
    d = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    no_voice = "--no-voice" in sys.argv
    work = SIM / f"work_{d['prefix']}"
    work.mkdir(parents=True, exist_ok=True)
    T = Text(work, F("bold"))
    if os.environ.get("LOCAL_PHOTO"):
        fake = {"author": "test", "license": "test", "title": "test", "license_url": ""}
        P = {k: (Path(os.environ["LOCAL_PHOTO"]), v, fake) for k, v in d["photos"].items()}
    else:
        P = {} if no_voice else fetch_photos(d, work)
    if not no_voice and len(P) < len(d["photos"]):
        sys.exit("写真が足りないので中止")
    build(d, plan(d), "short", SIZE, work, speaker(work, no_voice, "+20%"), T, P,
          free_bgm=None if no_voice else "bgm_orchestra12")
    thumb(d, P, SIM / f"{d['prefix']}_short_thumb.jpg", Text(work, F("black")), work)
    m = meta(d, P)
    if "人気" in json.dumps(m, ensure_ascii=False):
        sys.exit("使わない言葉が入っている")
    (SIM / f"{d['prefix']}_meta.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
