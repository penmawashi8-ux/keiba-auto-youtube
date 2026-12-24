#!/usr/bin/env python3
"""障害レース用の力の見積もり。平地のモデル（芝G1/G2で学習）は使わず、2022年以降の障害戦の着順だけで作る。

各馬の力を「着順の並びが一番起こりやすくなる値」で求める（Plackett-Luce）。
 ・新しいレースほど重く見る（half: 重みが半分になる日数）
 ・走った数が少ない馬は、障害馬全体の平均へ寄せる（prior）
 ・騎手の力も同じ計算の中で少しだけ見る（jprior）
使い方: python scripts/sim_jump.py make <prefix> <年間結果のフォルダ>   sim/<prefix>_entries.json → sim/<prefix>_cg_input.json
        python scripts/sim_jump.py eval <年間結果のフォルダ>    過去の重賞で、その日より前の成績だけを使ってどれだけ当たるか
"""
import datetime as dt
import json
import math
import random
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

GRADED = ("中山大障害", "中山グランドJ", "中山グランドジャンプ", "京都ハイ", "京都HJ", "東京ハイ", "東京HJ", "阪神スプリング", "阪神SJ",
          "小倉サマー", "新潟ジャンプ", "阪神ジャンプ", "京都ジャンプ", "東京オータム", "小倉ジャンプ")


def load(folder) -> list[dict]:
    out = []
    for p in sorted(Path(folder).glob("*20*.jsonl")):
        for x in p.read_text(encoding="utf-8").splitlines():
            if '"surface": "障"' in x:
                r = json.loads(x)
                r["day"] = dt.date.fromisoformat(r["date"]).toordinal()
                r["order"] = [(h["horse_id"], h["jockey_id"]) for h in sorted((h for h in r["runners"] if h["pos"]), key=lambda h: h["pos"])]
                # 競走中止（落馬など）: 着順が付かないので並びには入れず、数だけ数える
                r["dnf"] = [h["horse_id"] for h in r["runners"] if not h["pos"] and h.get("status") in ("中止", "中")]
                if len(r["order"]) >= 4:
                    out.append(r)
    return sorted(out, key=lambda r: r["day"])


def is_graded(r) -> bool:
    return any(g in r["race_name"] for g in GRADED)


def fit(races, day, half=540.0, prior=1.0, jprior=0.25, depth=6, long_w=1.0, iters=120, big_w=1.0):
    """day より前のレースだけで、馬と騎手の力を求める。depth: 上位何着までの並びを使うか"""
    use = [(r, 0.5 ** ((day - r["day"]) / half) * (long_w if r["distance"] >= 3300 else 1.0)
            * (big_w if r["venue"] == "中山" and r["distance"] >= 4000 else 1.0)) for r in races if r["day"] < day]
    H, J = {}, {}
    for r, _ in use:
        for h, j in r["order"]:
            H.setdefault(h, 0.0)
            J.setdefault(j, 0.0)
    for _ in range(iters):
        gh, gj = {h: -v / prior for h, v in H.items()}, {j: -v / jprior for j, v in J.items()}
        ch, cj = {h: 1 / prior for h in H}, {j: 1 / jprior for j in J}
        for r, w in use:
            o = r["order"]
            e = [math.exp(H[h] + J[j]) for h, j in o]
            tail = [0.0] * (len(o) + 1)
            for k in range(len(o) - 1, -1, -1):
                tail[k] = tail[k + 1] + e[k]
            a = b = 0.0
            for k, (h, j) in enumerate(o):
                if k < min(depth, len(o) - 1):
                    a += 1 / tail[k]
                    b += 1 / tail[k] ** 2
                g = w * ((1.0 if k < min(depth, len(o) - 1) else 0.0) - e[k] * a)
                c = w * max(e[k] * a - e[k] ** 2 * b, 1e-6)
                gh[h] += g
                gj[j] += g
                ch[h] += c
                cj[j] += c
        step = 0.0
        for h in H:
            d = 0.7 * gh[h] / ch[h]
            H[h] += d
            step = max(step, abs(d))
        for j in J:
            J[j] += 0.7 * gj[j] / cj[j]
        if step < 0.004:
            break
    return H, J


def probs(sc):
    m = max(sc)
    e = [math.exp(x - m) for x in sc]
    return [x / sum(e) for x in e]


def _one(a):
    races, r, kw = a
    H, J = fit(races, r["day"], **kw)
    p = probs([H.get(h, -0.3) + J.get(j, 0.0) for h, j in r["order"]])
    odds = {h["horse_id"]: h["odds"] for h in r["runners"]}
    q = [1 / (odds[h] or 999) for h, _ in r["order"]]
    top = max(range(len(p)), key=lambda i: p[i])
    return (-math.log(p[0]), math.log(len(p)), -math.log(q[0] / sum(q)), top == 0, top < 3, q.index(max(q)) == 0, q.index(max(q)) < 3)


def evaluate(races, kw, since="2024-01-01", pool=None):
    t = [r for r in races if r["date"] >= since and is_graded(r)]
    res = list(pool.map(_one, [([x for x in races if x["day"] < r["day"]], r, kw) for r in t]))
    n = len(res)
    return [sum(x[k] for x in res) / n for k in range(7)] + [n]


PARAM = dict(half=900.0, prior=2.0, jprior=0.25, depth=6, long_w=1.5, big_w=4.0, iters=80)
# ↑ 2024年以降の障害124レースで比べて決めた。big_w（中山の大障害・グランドJの結果を重く見る）は過去7回の大レースで
#   外れの大きさが 1.94 → 1.64（均等なら 2.27）、重賞32レースでも 1.79 → 1.73 に下がった
N_RUNS = 10000
BASE_TIME = 287.0                     # 勝ち時計の目安（2025年 4分46秒8、2024〜26年の中山の大障害・グランドJと同じくらい）


def is_jump(r) -> bool:
    n = r.get("race_name", "")
    return "障害" in n or "ジャンプ" in n or bool(re.search(r"J(\(|$)|JS", n))


def make(prefix: str, folder: str) -> None:
    ent = json.loads(Path(f"sim/{prefix}_entries.json").read_text(encoding="utf-8"))
    careers = json.loads(Path(f"sim/{prefix}_careers.json").read_text(encoding="utf-8"))
    races = load(folder)
    day = dt.date.fromisoformat(ent["date"]).toordinal()
    races = [r for r in races if r["day"] < day]
    H, J = fit(races, day, **PARAM)
    jid = {}
    for r in races:                                       # 騎手: 出馬表はフルネーム、年間結果は短い名前＋番号
        for h in r["runners"]:
            jid[h["jockey"]] = h["jockey_id"]
    hs = ent["horses"]
    drawn = ent["drawn"]
    hs = sorted(hs, key=lambda h: h["umaban"]) if drawn else hs
    n = len(hs)
    rows = []
    for i, h in enumerate(hs):
        num = h["umaban"] if drawn else i + 1
        waku = h["waku"] if drawn else (num if n <= 8 else min(8, num) if num <= 16 - n else 8 - (n - num) // 2)
        mine = [(r, x) for r in races for x in r["runners"] if x["horse_id"] == h["horse_id"]]
        ran = [(r, x) for r, x in mine if x["pos"] or x.get("status") == "中止"]
        big = [(r, x) for r, x in ran if r["venue"] == "中山" and r["distance"] >= 4000]
        gr = [(r, x) for r, x in ran if is_graded(r)]
        key = max((k for k in jid if h["jockey"].startswith(k)), key=len, default=None)
        past = [r for r in careers.get(h["horse_id"], []) if is_jump(r) and r.get("passing") and r.get("field")]
        st = []
        for r in past:
            p1 = [int(v) for v in r["passing"].split("-") if v.isdigit()]
            if p1:
                st.append((p1[0] - 1) / max(r["field"] - 1, 1))
        style = sum(st) / len(st) if st else 0.5
        last = max(careers.get(h["horse_id"], []), key=lambda r: r["date"], default=None)
        strong = []
        if big:
            b3 = sum((x["pos"] or 99) <= 3 for _, x in big)
            w = sum(x["pos"] == 1 for _, x in big)
            strong.append(["中山の大障害・グランドジャンプ", f"{len(big)}回走って{w}勝・3着以内{b3}回"])
        if gr:
            strong.append(["障害の重賞", f"{len(gr)}回走って3着以内{sum((x['pos'] or 99) <= 3 for _, x in gr)}回"])
        rows.append({"name": h["horse"], "num": num, "waku": waku, "jockey": h["jockey"], "style": style,
                     "style_name": "逃げ・先行" if style < 0.25 else "先行〜好位" if style < 0.45 else "中団" if style < 0.7 else "後方",
                     "starts": len(ran), "wins": sum(x["pos"] == 1 for _, x in ran), "coat": h.get("coat", ""),
                     "score": H.get(h["horse_id"], -0.3) + J.get(jid.get(key), 0.0), "n_history": len(ran), "strong": strong, "weak": [],
                     "last": {"date": last["date"], "race": last["race_name"], "pos": last["pos"]} if last and last.get("pos") else None,
                     "rating": None, "intl": False})
        print(f"{num:>2} {h['horse']:<10} 点 {rows[-1]['score']:+.2f}（馬 {H.get(h['horse_id'], float('nan')):+.2f} 騎手 {key} {J.get(jid.get(key), 0):+.2f}）"
              f" 障害{len(ran)}戦{rows[-1]['wins']}勝 位置取り {style:.2f}")
    rnd = random.Random(20261226)
    cnt = [[0] * n for _ in range(n)]
    best, exp = None, sorted(range(n), key=lambda i: -rows[i]["score"])
    for _ in range(N_RUNS):
        perf = [r["score"] - math.log(-math.log(rnd.random() or 1e-12)) for r in rows]
        o = sorted(range(n), key=lambda i: -perf[i])
        for k, i in enumerate(o):
            cnt[i][k] += 1
        gap = perf[o[0]] - perf[o[-1]]
        if o[0] == exp[0] and perf[o[0]] - perf[o[1]] < 0.8:            # 見せる1回: 評価の順に最も近い回
            d = sum(abs(o.index(i) - exp.index(i)) for i in range(n)) + abs(gap - 4.5)
            if best is None or d < best[0]:
                best = (d, perf, o)
    _, perf, o = best
    k = 8.0 / (perf[o[0]] - perf[o[-1]])                                 # 1着から最下位まで約8秒（障害の大レースのばらけ方）
    order = sorted(range(n), key=lambda i: -cnt[i][0])
    for i, r in enumerate(rows):
        r.update(win=cnt[i][0] / N_RUNS, top2=sum(cnt[i][:2]) / N_RUNS, top3=sum(cnt[i][:3]) / N_RUNS, rank=order.index(i) + 1)
    out = {"race": {**{a: b for a, b in ent.items() if a != "horses"}, "surface": "障"}, "going": "良", "n_runs": N_RUNS, "two": False,
           "jump": True, "horses": rows, "shown": [[rows[i]["name"], round(BASE_TIME + k * (perf[o[0]] - perf[i]), 2)] for i in o]}
    Path(f"sim/{prefix}_cg_input.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for i in order:
        print(f"{rows[i]['rank']:>2}位 {rows[i]['name']} 勝率 {rows[i]['win']:.1%} 3着内 {rows[i]['top3']:.1%}")
    print("見せる回:", [(m, t) for m, t in out["shown"]])


if __name__ == "__main__" and sys.argv[1] == "make":
    make(sys.argv[2], sys.argv[3])
if __name__ == "__main__" and sys.argv[1] == "eval":
    R = load(sys.argv[2])
    print(len(R), "レース / 重賞", sum(map(is_graded, R)), "/ 中止", sum(len(r["dnf"]) for r in R))
    with ProcessPoolExecutor(4) as ex:
        base = dict(half=540.0, prior=1.0, jprior=0.25, depth=6, long_w=1.0, iters=40)
        for ch in ({}, {"half": 365.0}, {"half": 900.0}, {"prior": 2.0}, {"prior": 0.5}, {"jprior": 0.05}, {"depth": 3}, {"long_w": 2.0}):
            v = evaluate(R, {**base, **ch}, pool=ex)
            print(f"{str(ch):18s} 損失 {v[0]:.3f}（均等 {v[1]:.3f} / オッズ {v[2]:.3f}） 1位が勝つ {v[3]:.0%} 3着内 {v[4]:.0%}（オッズ1位 {v[5]:.0%} / {v[6]:.0%}） {v[7]}レース")
