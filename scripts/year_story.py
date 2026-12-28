#!/usr/bin/env python3
"""年間まとめ動画の台本（data/story/year<年>_<企画>_review.json）を、集計の数字だけから作る。動画は race_review_video.py。

企画: g1（G1全勝ち馬と最多勝）/ take（武豊の単勝を全部買ったら）/ payout（3連単の年間ランキング）/ jockey（騎手の単勝回収率）
数字は races.jsonl と year_summary.json（year_names.py でフルネーム入り）から計算し、手で書かない。
手で書くのは記録の説明（出典つき）と写真だけ（data/year_story/notes2026.json）。
使い方: python scripts/year_story.py <races.jsonl> <summary.json> <notes.json> <出力フォルダ>
"""
import json
import sys
from pathlib import Path

G1NAME = {"フェブラリーS": "フェブラリーステークス", "天皇賞(春)": "天皇賞・春", "天皇賞(秋)": "天皇賞・秋", "NHKマイルC": "NHKマイルカップ",
          "スプリンターズS": "スプリンターズステークス", "マイルCS": "マイルチャンピオンシップ", "ジャパンC": "ジャパンカップ",
          "チャンピオンズC": "チャンピオンズカップ", "阪神JF": "阪神ジュベナイルフィリーズ", "朝日杯FS": "朝日杯フューチュリティステークス",
          "ホープフルS": "ホープフルステークス"}


def big(say, lines, label="", sub=(), **k):
    return dict(type="big", say=say, lines=lines, label=label, sub=list(sub), **k)


def rows(say, rs, label=""):
    return dict(type="rows", say=say, rows=rs, label=label)


def sc(key, head, pages, photo=None, **k):
    return dict(key=key, head=head, photo=photo, pages=pages, **k)


def title(head, lines, say, photo="title", key="title", mn=4):
    return dict(key=key, photo=photo, head=head, lines=lines, say=say, min=mn)


def md(s):
    return f"{int(s[5:7])}月{int(s[8:10])}日"


def man(v):      # 58367060 → 5836万7060円
    return f"{v // 10000}万{v % 10000}円".replace("万0円", "万円") if v >= 10000 else f"{v:,}円"


def pays(r, kind):
    return {int(c[0]): v for c, v, _ in r["payout"].get(kind, [])}


def bets(R, f):
    n = w = y = 0
    for r in R:
        win = pays(r, "単勝")
        for h in r["runners"]:
            if h["odds"] is None or (h["pos"] is None and h.get("status") in ("取消", "除外")):
                continue
            if f(r, h):
                n, w, y = n + 1, w + (h["pos"] == 1), y + win.get(h["umaban"], 0)
    return dict(n=n, w=w, back=y, spent=n * 100, roi=round(y / n, 1))


def pt(v):
    return f"{v:.1f}%"


def main():
    R = [json.loads(x) for x in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines()]
    S = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    N = json.loads(Path(sys.argv[3]).read_text(encoding="utf-8"))
    out, Y = Path(sys.argv[4]), N["year"]
    last = md(S["last_date"])
    assert S["races"] == len(R) == N["races"], (S["races"], len(R))
    full = {x["id"]: x.get("full") or x["name"] for k in ("jockey_win", "jockey_most_wins") for x in S[k]}
    full.update(N["jockey_names"])
    PH = N["photos"]
    VEN = {v: v for v in ("東京", "中山", "京都", "阪神", "中京", "福島", "新潟", "小倉") if v in PH}
    cyc = list(VEN)
    base = f"集計：{Y}年のJRA全{len(R):,}レース（1月4日〜{last}）"

    def save(ep, long, short, photos, tl, ts, note):
        d = dict(prefix=f"year{Y}_{ep}", race_name=f"{Y}年まとめ", year=Y, photos={k: PH[v] for k, v in photos.items()}, long=long, short=short,
                 thumb=tl, s_thumb=ts, bgm=N["bgm"][ep], sharp_bg=True, say_fix=N["say_fix"], note=note)
        used = {s.get("photo") for s in long + short} | {s.get("bg") for s in long + short} | {"thumb", "bg"}
        d["photos"] = {k: v for k, v in d["photos"].items() if k in used}
        (out / f"year{Y}_{ep}_review.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")

    # ------------------------------------------------ G1
    g1 = [(r, h) for r in R if r["grade"] == "G1" for h in r["runners"] if h["pos"] == 1]
    assert len(g1) == 24
    long = [title(f"{Y}年 JRA総まとめ", ["G1全24レースの", "勝ち馬"], f"{Y}年のJRA、平地のG1は全部で24レース。勝ち馬をすべて振り返ります。最後に、今年いちばんG1を勝った騎手も発表します。", mn=6)]
    cnt = {}
    alt = {("大阪杯", "クロワデュノール"): "クロワデュノール2", ("有馬記念", "クロワデュノール"): "クロワデュノール3", ("皐月賞", "ロブチェン"): "ロブチェン2"}
    alt = {k: v for k, v in alt.items() if v in PH}
    for r, h in g1:
        cnt.setdefault(h["horse"], []).append(G1NAME.get(r["race_name"], r["race_name"]))
        nm, jk = G1NAME.get(r["race_name"], r["race_name"]), full[h["jockey_id"]]
        nt = N["g1_notes"].get(r["race_name"], {})
        long.append(sc("g1", f"{md(r['date'])}　{nm}",
                       [big(f"{nm}。勝ったのは、{h['horse']}。{jk}騎手。{nt.get('say', '')}", ["*" + h["horse"]], f"{r['venue']} {'ダート' if r['surface'] == 'ダ' else '芝'}{r['distance']}m",
                            [f"{jk}騎手　単勝{h['odds']}倍"] + ([nt["show"]] if nt.get("show") else []))],
                       (alt.pop((r["race_name"], h["horse"]), h["horse"]) if h["horse"] in PH else None), bg=r["venue"], min=4))
    multi = sorted(((k, v) for k, v in cnt.items() if len(v) > 1), key=lambda x: -len(x[1]))
    assert [(k, len(v)) for k, v in multi] == [("クロワデュノール", 3), ("ロブチェン", 2)]
    long.append(sc("multi", "今年いちばんG1を勝った馬", [
        big(f"24レースのうち、いちばん多く勝った馬は、クロワデュノール。{'、'.join(multi[0][1])}の、3勝です。", ["*3勝"], "クロワデュノール", multi[0][1], size=170),
        ], "クロワデュノール"))
    jc = {}
    for r, h in g1:
        jc.setdefault(h["jockey_id"], []).append((r["race_name"], h["horse"]))
    top = sorted(jc.items(), key=lambda x: -len(x[1]))
    m = len(top[0][1])
    tie = [k for k, v in top if len(v) == m]
    assert m == 4 and sorted(full[k] for k in tie) == sorted(["武豊", "松山弘平", "C.ルメール"])
    jj = "、".join(full[k] + "騎手" for k in tie)
    long.append(sc("jk", "今年いちばんG1を勝った騎手", [
        rows(f"では、いちばんG1を勝った騎手は、だれか。答えは、{jj}。3人が、4勝で並びました。", [["*4勝", full[k], ""] for k in tie], "JRA・平地G1の勝利数"),
        big("年間のG1最多勝で、3人以上が並ぶのは、1998年以来、28年ぶりです。", ["*28年ぶり"], "3人以上が最多勝で並ぶのは", ["1998年以来（競馬チャンネル調べ）"], size=170)], None, answer=True, bg="bg"))
    p1 = S["top_payouts"]["3連単"][0]
    long.append(sc("rec", "記録が生まれた1年", [
        big(f"そして1月には、JRA史上最高の配当も出ました。{p1['venue']}{p1['race_no']}レースの3連単、{man(p1['yen'])}です。", ["*" + man(p1["yen"])], f"{md(p1['date'])} {p1['venue']}{p1['race_no']}R 3連単", ["JRA史上最高配当"]),
        ], None, bg="小倉"))
    long.append(title(f"{Y}年 JRA総まとめ", ["あなたの", "ベストレースは？"], f"以上、{Y}年のG1、全24レースでした。あなたのベストレースは、どれですか。コメントで教えてください。", photo="end", key="end", mn=6))
    short = [title(f"{Y}年 JRA・G1", ["今年G1を", "いちばん勝ったのは？"], "2026年のJRA、G1をいちばん多く勝ったのは、だれか。", mn=3),
             sc("multi", "馬では", [big(f"馬では、クロワデュノール。{'、'.join(multi[0][1])}の3勝。", ["*3勝"], "クロワデュノール", [" / ".join(multi[0][1])], size=190)], "クロワデュノール"),
             sc("jk", "騎手では", [rows(f"騎手では、{jj}。3人が、4勝で並びました。", [["*4勝", full[k], ""] for k in tie], "JRA・平地G1の勝利数"),
                               big("3人以上が並ぶのは、28年ぶりです。", ["*28年ぶり"], "3人以上が並ぶのは", ["1998年以来"], size=170)], None, answer=True, bg="bg"),
             title("全24レースは、横長の本編で", ["あなたの", "ベストレースは？"], "あなたのベストレースは、どれですか？", photo="end", key="end", mn=3)]
    save("g1", long, short, dict({k: k for k in PH if k.rstrip("23") in cnt}, **VEN, title="g1_title", end="g1_end", bg="g1_bg", thumb="g1_thumb"),
         dict(tag=f" {Y}年 JRA総まとめ ", lines=["G1全24", "レース", "28年ぶり決着"]), dict(tag=f" {Y}年 JRA総まとめ ", lines=["G1最多勝は", "28年ぶりの", "決着"]), base)

    # ------------------------------------------------ 武豊
    T = N["take_id"]
    al, G = bets(R, lambda r, h: h["jockey_id"] == T), bets(R, lambda r, h: h["jockey_id"] == T and r["grade"] == "G1")
    gr = bets(R, lambda r, h: h["jockey_id"] == T and r["grade"] in ("G1", "G2", "G3"))
    ot = bets(R, lambda r, h: h["jockey_id"] == T and r["grade"] not in ("G1", "G2", "G3"))
    assert al["roi"] == S["take"]["win_roi"] and al["n"] == S["take"]["rides"]
    mon = [(int(k[5:]), v) for k, v in S["take"]["months"].items()]
    plus = [k for k, v in mon if v["win_roi"] >= 100]
    bm = max(mon, key=lambda x: x[1]["win_roi"])
    tg = [(r, h) for r, h in g1 if h["jockey_id"] == T]
    tb, tG = f"{al['spent']:,}円", f"{G['back']:,}円"
    long = [title(f"{Y}年まとめ　武豊", ["武豊の単勝を1年間", "買い続けたら？"], f"もし、{Y}年の武豊騎手の単勝を、1年間ずっと100円ずつ買い続けたら。結果は、プラスか、マイナスか。JRAの全レースで計算しました。", mn=6),
            sc("rule", "ルール", [rows(f"対象は、武豊騎手が今年JRAで騎乗した、{al['n']}レースすべて。単勝を100円ずつ、買ったことにします。", [["回数", f"{al['n']}レース", ""], ["買い方", "単勝100円ずつ", ""], ["使ったお金", tb, ""]])], "take"),
            sc("win", f"{al['n']}回乗って、何勝した？", [big(f"武豊騎手の今年の成績は、{al['n']}回乗って、{al['w']}勝。およそ{round(al['n'] / al['w'], 1)}回に1回、勝った計算です。", [f"*{al['w']}勝"], f"JRAで{al['n']}回騎乗", [f"勝率 {100 * al['w'] / al['n']:.1f}%"], size=190)], "take"),
            sc("all", "全部買い続けた結果", [
                big(f"{tb}使って、戻ってきたのは、{al['back']:,}円。", [f"{al['back']:,}円"], f"{tb} → 戻ってきたお金", size=170),
                big(f"回収率は、{pt(al['roi'])}。{al['spent'] - al['back']:,}円のマイナスです。", ["*" + pt(al["roi"])], "単勝の回収率", [f"{al['spent'] - al['back']:,}円のマイナス"], size=190)], "take"),
            sc("month", "月ごとに見ると", [big(f"月ごとに見ると、プラスになったのは、{'、'.join(f'{k}月' for k in plus)}の{len(plus)}か月。いちばん良かったのは{bm[0]}月で、回収率は{pt(bm[1]['win_roi'])}でした。", ["・".join(f"{k}月" for k in plus)], "プラスになった月", [f"いちばん良かったのは{bm[0]}月（{pt(bm[1]['win_roi'])}）"])], None, bg="take"),
            sc("q", "では、G1だけ買ったら？", [
                big(f"では、G1だけに絞ったら、どうなるか。今年、武豊騎手が乗ったG1は{G['n']}レース。{G['spent']:,}円分です。", [f"{G['n']}レース"], "G1の騎乗数", [f"使ったお金 {G['spent']:,}円"], size=170),
                big(f"戻ってきたのは、{tG}。回収率は、{pt(G['roi'])}。お金は、2.5倍になっていました。", ["*" + pt(G["roi"])], "G1だけの単勝回収率", [f"{G['spent']:,}円 → {tG}"], size=190)], "take", answer=True)]
    assert 2.45 < G["roi"] / 100 < 2.55
    for r, h in tg:
        nm = G1NAME.get(r["race_name"], r["race_name"])
        nt = N["take_notes"].get(r["race_name"], {})
        long.append(sc("tg", f"{md(r['date'])}　{nm}", [big(f"{nm}、{h['horse']}。100円が{pays(r, '単勝')[h['umaban']]:,}円に。{nt.get('say', '')}", ["*" + h["horse"]], "武豊騎手が勝ったG1", [f"単勝 {pays(r, '単勝')[h['umaban']]:,}円"] + ([nt["show"]] if nt.get("show") else []))],
                       h["horse"] if h["horse"] in PH else "take", min=4))
    long.append(sc("cmp", "レースの格で、こんなに違う", [rows(f"まとめると、G1の回収率は{pt(G['roi'])}。重賞全体で{pt(gr['roi'])}。それ以外のレースは、{pt(ot['roi'])}でした。大きなレースほど、強い1年だったんです。",
                [["*G1", pt(G["roi"]), f"{G['n']}レース"], ["重賞すべて", pt(gr["roi"]), f"{gr['n']}レース"], ["それ以外", pt(ot["roi"]), f"{ot['n']}レース"]], "武豊騎手の単勝回収率")], None, bg="take"))
    long.append(title(f"{Y}年まとめ　武豊", ["あなたが好きな", "武豊の勝利は？"], "あなたが今年、いちばん心に残った武豊騎手の勝利は、どれですか。コメントで教えてください。", photo="end", key="end", mn=6))
    short = [title(f"{Y}年まとめ", ["武豊の単勝を1年間", "買い続けたら？"], f"{Y}年、武豊騎手の単勝を1年間、ぜんぶ買い続けたら？", mn=3),
             sc("all", f"全{al['n']}レースを100円ずつ", [big(f"{al['n']}レースで、回収率は{pt(al['roi'])}。{al['spent'] - al['back']:,}円のマイナス。", [pt(al["roi"])], "単勝の回収率", [f"{al['spent'] - al['back']:,}円のマイナス"], size=190)], "take"),
             sc("q", f"では、G1だけなら？", [big(f"ところが、G1の{G['n']}レースだけに絞ると、回収率は、{pt(G['roi'])}！", ["*" + pt(G["roi"])], "G1だけの単勝回収率", [f"{G['spent']:,}円 → {tG}"], size=190)], "take", answer=True),
             sc("tgs", "勝ったG1は4つ", [rows(f"勝ったのは、{'、'.join(G1NAME.get(r['race_name'], r['race_name']) for r, _ in tg)}。大きなレースに、強い1年でした。", [[f"{int(r['date'][5:7])}月", h["horse"], f"{pays(r, '単勝')[h['umaban']]:,}円"] for r, h in tg], "馬と、単勝の配当")], None, bg="take"),
             title("くわしくは、横長の本編で", ["心に残った", "武豊の勝利は？"], "心に残った武豊騎手の勝利は、どれですか？", photo="end", key="end", mn=3)]
    save("take", long, short, dict({h["horse"]: h["horse"] for _, h in tg if h["horse"] in PH}, take="take", title="take", end="take22", bg="take22", thumb="take_thumb"),
         dict(tag=f" {Y}年 全{al['n']}レース ", lines=["武豊の単勝を", "1年間ずっと", "買い続けたら？"]), dict(tag=f" {Y}年 全{al['n']}レース ", lines=["武豊の単勝を", "1年間", "買い続けたら？"]), base)

    # ------------------------------------------------ 最高配当
    tp = S["top_payouts"]["3連単"][:10]
    by = {(r["date"], r["venue"], r["race_no"]): r for r in R}
    v = [max(p[1] or 0 for p in r["payout"]["3連単"]) for r in R if r["payout"].get("3連単")]
    n10, n100, avg = sum(x >= 100000 for x in v), sum(x >= 1000000 for x in v), round(sum(v) / len(v))
    long = [title(f"{Y}年まとめ　3連単", ["100円が5836万円", "年間高配当TOP10"], f"100円が、5836万円に。{Y}年は、JRA史上最高の配当が出た1年でした。3連単の高配当、ベスト10を、10位から発表します。", mn=6)]
    for i in range(9, -1, -1):
        x = tp[i]
        r = by[(x["date"], x["venue"], x["race_no"])]
        od = {h["horse"]: h["odds"] for h in r["runners"]}
        nm = f"{x['venue']}{x['race_no']}R {x['race_name']}"
        nt = N["pay_notes"].get(str(i + 1), {})
        pg = [big(f"第{i + 1}位。{md(x['date'])}、{x['venue']}{x['race_no']}レース、{x['race_name']}。3連単は、{man(x['yen'])}。" + (f"勝ったのは、単勝{od[x['horses'][0]]}倍の{x['horses'][0]}でした。" if i > 2 else ""), ["*" + man(x["yen"])], f"第{i + 1}位　3連単", [f"{md(x['date'])}　{nm}"] + ([f"1着 {x['horses'][0]}（単勝{od[x['horses'][0]]}倍）"] if i > 2 else []))]
        if i < 3:
            pg.append(rows(f"1着は、単勝{od[x['horses'][0]]}倍の{x['horses'][0]}。2着は{od[x['horses'][1]]}倍の{x['horses'][1]}、3着は{od[x['horses'][2]]}倍の{x['horses'][2]}でした。" + nt.get("say", ""),
                           [[f"{k + 1}着", hh, f"{od[hh]}倍"] for k, hh in enumerate(x["horses"])], "単勝オッズ"))
        if nt.get("page"):
            pg.append(big(nt["page"]["say"], nt["page"]["lines"], nt["page"]["label"], nt["page"].get("sub", [])))
        long.append(sc(f"p{i + 1}", f"第{i + 1}位" if i else "第1位　JRA史上最高配当", pg, "ファミリータイム" if "ファミリータイム" in x["horses"] else None, bg=x["venue"], **({"answer": True} if i == 0 else {})))
    long.append(sc("stat", "3連単10万円超えは、どのくらい出る？", [
        big(f"では、3連単の配当が10万円を超えたレースは、どのくらいあったのか。全{len(v):,}レースのうち、{n10}レース。およそ{round(len(v) / n10)}レースに1回です。", [f"*{n10}レース"], f"10万円超え（全{len(v):,}レース中）", [f"およそ{round(len(v) / n10)}レースに1回"]),
        big(f"100万円を超えたのは、{n100}レースでした。", [f"*{n100}レース"], "100万円超え", [f"およそ{round(len(v) / n100)}レースに1回"])], None, bg="bg"))
    long.append(title(f"{Y}年まとめ　3連単", ["今年の最高配当は", "いくらでしたか？"], "あなたの今年の最高配当は、いくらでしたか。コメントで教えてください。", photo="end", key="end", mn=5))
    x1 = tp[0]
    r1 = by[(x1["date"], x1["venue"], x1["race_no"])]
    o1 = {h["horse"]: h["odds"] for h in r1["runners"]}
    short = [title(f"{Y}年まとめ", ["今年の3連単", "最高配当はいくら？"], f"{Y}年の、3連単の最高配当。いくらだったか、わかりますか？", mn=3),
             sc("p3", "第3位", [big(f"第3位。{tp[2]['race_name']}、{man(tp[2]['yen'])}。", [man(tp[2]["yen"])], f"{md(tp[2]['date'])} {tp[2]['venue']}{tp[2]['race_no']}R", [tp[2]["race_name"]])], "ファミリータイム" if "ファミリータイム" in tp[2]["horses"] else None, bg=tp[2]["venue"]),
             sc("p2", "第2位", [big(f"第2位。{md(tp[1]['date'])}、{tp[1]['venue']}{tp[1]['race_no']}レース、{man(tp[1]['yen'])}。", [man(tp[1]["yen"])], f"{md(tp[1]['date'])} {tp[1]['venue']}{tp[1]['race_no']}R", [tp[1]["race_name"]])], None, bg=tp[1]["venue"]),
             sc("p1", "第1位　JRA史上最高配当", [big(f"そして第1位。{md(x1['date'])}、{x1['venue']}{x1['race_no']}レース、{man(x1['yen'])}！ JRA史上最高配当です。", ["*" + man(x1["yen"])], f"{md(x1['date'])} {x1['venue']}{x1['race_no']}R", ["100円が、この金額に"]),
                                          rows(f"勝った{x1['horses'][0]}の単勝は、{o1[x1['horses'][0]]}倍でした。的中は、わずか1票。", [[f"{k + 1}着", hh, f"{o1[hh]}倍"] for k, hh in enumerate(x1["horses"])], "単勝オッズ")], None, answer=True, bg=x1["venue"]),
             title("TOP10は、横長の本編で", ["今年の最高配当は", "いくらだった？"], "あなたの今年の最高配当は、いくらでしたか？", photo="end", key="end", mn=3)]
    ph = dict(title="kokura", end="nakayama", bg="nakayama", thumb="kokura", **VEN)
    ph.update({"ファミリータイム": "ファミリータイム"})
    save("payout", long, short, ph, dict(tag=f" {Y}年 3連単TOP10 ", lines=["100円が", "5836万円", "史上最高配当"], maxw=1350), dict(tag=f" {Y}年 3連単 ", lines=["100円が", "5836万円", "史上最高"]), base)

    # ------------------------------------------------ 騎手の単勝回収率
    J = S["jockey_win"]
    nj, over = len(J), sum(x["win_roi"] >= 100 for x in J)
    ren = full
    mw = S["jockey_most_wins"][0]
    assert mw["name"].startswith("ルメ") and mw["wins"] == 176
    mi = next(x for x in J if ren[x["id"]] == "岩田望来")
    rk = J.index(mi) + 1
    long = [title(f"{Y}年まとめ　騎手", ["単勝を買い続けて", "回収率1位の騎手は？"], f"{Y}年、単勝を1年間買い続けて、回収率がいちばん高かった騎手は、だれか。年間{S['min_rides']}回以上騎乗した{nj}人を、全レースで計算しました。", mn=6),
            sc("lem", "まず、最多勝のルメール騎手は？", [big(f"まず、今年いちばん勝った、ルメール騎手。{mw['wins']}勝で、リーディングジョッキーです。単勝を全部買い続けると、回収率は{pt(mw['win_roi'])}。実は、マイナスでした。", [pt(mw["win_roi"])], f"C.ルメール騎手　{mw['wins']}勝", ["単勝の回収率（100%でプラスマイナスゼロ）"], size=190)], "ルメール" if "ルメール" in PH else None, bg="bg"),
            sc("over", "プラスになったのは何人？", [big(f"では、{nj}人のうち、回収率が100パーセントを超えた騎手は、何人いたのか。わずか{over}人でした。その上位10人を、10位から発表します。", [f"*{over}人"], f"{nj}人中、100%を超えたのは", size=190)], None, bg="bg")]
    for i in range(9, -1, -1):
        x = J[i]
        b = x["best"]
        nt = "" if i > 2 else f"一番の配当は、{b['horse']}の{b['yen']:,}円。"
        long.append(sc(f"j{i + 1}", f"第{i + 1}位", [big(f"第{i + 1}位、{ren[x['id']]}騎手。回収率、{pt(x['win_roi'])}。{x['rides']}回騎乗して、{x['wins']}勝。{nt}", [ren[x["id"]], "*" + pt(x["win_roi"])], f"第{i + 1}位　単勝の回収率", [f"{x['rides']}回騎乗・{x['wins']}勝", f"一番の配当 {b['yen']:,}円（{b['horse']}）"])], None, bg=cyc[i % len(cyc)], min=5, **({"answer": True} if i == 0 else {})))
    w0 = J[0]
    rest = round((w0["win_back"] - w0["best"]["yen"]) / w0["rides"], 1)
    long.append(sc("why", "1位の理由", [big(f"1位の{ren[w0['id']]}騎手は、{w0['wins']}勝。勝った数は多くありませんが、{w0['best']['yen']:,}円の大きな配当がありました。この1勝を除くと、回収率は{pt(rest)}です。", [pt(rest)], "一番の配当を除くと", ["1勝の大きさで、順位が変わる"], size=170)], None, bg=cyc[-1]))
    gain = sorted(J, key=lambda q: q["spent"] - q["win_back"])
    ga = [(ren[q["id"]], q["win_back"] - q["spent"]) for q in gain[:3]]
    long.append(sc("gain", "増えた金額で並べると？", [rows(f"では、増えた金額で並べると、どうなるか。1位は、{ga[0][0]}騎手の、プラス{ga[0][1]:,}円。乗った回数が多いぶん、順位が入れ替わります。", [[("*" if k == 0 else "") + f"{k + 1}位", a, f"+{b:,}円"] for k, (a, b) in enumerate(ga)], "100円ずつ買い続けて増えた金額")], None, bg=cyc[-2]))
    long.append(sc("mirai", "注目は岩田望来騎手", [big(f"注目は、{rk}位の岩田望来騎手。今年{mi['wins']}勝は、ルメール騎手に次ぐ2番目の多さ。たくさん勝って、しかも買い続けてプラスでした。", [f"*{mi['wins']}勝で{pt(mi['win_roi'])}"], "岩田望来騎手", ["勝利数は全体の2番目"])], None, bg=cyc[-3]))
    assert S["jockey_most_wins"][1]["id"] == mi["id"]
    pl = S["jockey_place"]
    long.append(sc("place", "複勝なら？", [rows(f"複勝でも計算しました。100パーセントを超えたのは、{sum(q['place_roi'] >= 100 for q in pl)}人だけ。1位は、{ren[pl[0]['id']]}騎手の、{pt(pl[0]['place_roi'])}でした。", [[("*" if k == 0 else "") + f"{k + 1}位", ren[q["id"]], pt(q["place_roi"])] for k, q in enumerate(pl[:3])], "複勝の回収率")], None, bg=cyc[-4]))
    long.append(title(f"{Y}年まとめ　騎手", ["来年買い続けたい", "騎手はだれ？"], "これは2026年の結果で、来年も同じになるとは限りません。あなたが来年、注目したい騎手はだれですか。コメントで教えてください。", photo="end", key="end", mn=6))
    short = [title(f"{Y}年まとめ　騎手", ["単勝を買い続けて", "回収率1位の騎手は？"], f"{Y}年、単勝を1年間買い続けて、回収率がいちばん高かった騎手は？", mn=3),
             sc("lem", "最多勝のルメール騎手は", [big(f"最多勝のルメール騎手は、回収率{pt(mw['win_roi'])}。実は、マイナス。", [pt(mw["win_roi"])], f"C.ルメール騎手　{mw['wins']}勝", size=190)], "ルメール" if "ルメール" in PH else None, bg="bg")]
    for i in (2, 1, 0):
        x = J[i]
        short.append(sc(f"j{i + 1}", f"第{i + 1}位", [big(f"第{i + 1}位、{ren[x['id']]}騎手。{pt(x['win_roi'])}。", [ren[x["id"]], "*" + pt(x["win_roi"])], "単勝の回収率", [f"{x['rides']}回騎乗・{x['wins']}勝"])], None, bg=cyc[i], **({"answer": True} if i == 0 else {})))
    short.append(title("TOP10は、横長の本編で", ["来年注目したい", "騎手はだれ？"], "あなたが来年、注目したい騎手は、だれですか？", photo="end", key="end", mn=3))
    ph = dict(title="jk_title", end="jk_title", bg="jk_bg", thumb="jk_thumb", **VEN)
    if "ルメール" in PH:
        ph["ルメール"] = "ルメール"
    save("jockey", long, short, ph, dict(tag=f" {Y}年 騎手{nj}人を計算 ", lines=["単勝を1年", "回収率1位の", "騎手は？"]), dict(tag=f" {Y}年 騎手{nj}人を計算 ", lines=["単勝を1年", "回収率1位の", "騎手は？"]), base)


if __name__ == "__main__":
    main()
