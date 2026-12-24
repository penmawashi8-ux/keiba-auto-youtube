#!/usr/bin/env python3
"""障害レース用の力の見積もり。平地のモデル（芝G1/G2で学習）は使わず、2022年以降の障害戦の着順だけで作る。

各馬の力を「着順の並びが一番起こりやすくなる値」で求める（Plackett-Luce）。
 ・新しいレースほど重く見る（half: 重みが半分になる日数）
 ・走った数が少ない馬は、障害馬全体の平均へ寄せる（prior）
 ・騎手の力も同じ計算の中で少しだけ見る（jprior）
使い方: python scripts/sim_jump.py eval <年間結果のフォルダ>    過去の重賞で、その日より前の成績だけを使ってどれだけ当たるか
"""
import datetime as dt
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

GRADED = ("中山大障害", "中山グランドJ", "中山グランドジャンプ", "京都ハイ", "京都HJ", "東京ハイ", "東京HJ", "阪神スプリング", "阪神SJ",
          "小倉サマー", "新潟ジャンプ", "阪神ジャンプ", "京都ジャンプ", "東京オータム", "小倉ジャンプ")


def load(folder) -> list[dict]:
    out = []
    for p in sorted(Path(folder).glob("20*.jsonl")):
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


def fit(races, day, half=540.0, prior=1.0, jprior=0.25, depth=6, long_w=1.0, iters=120):
    """day より前のレースだけで、馬と騎手の力を求める。depth: 上位何着までの並びを使うか"""
    use = [(r, 0.5 ** ((day - r["day"]) / half) * (long_w if r["distance"] >= 3300 else 1.0)) for r in races if r["day"] < day]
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


if __name__ == "__main__" and sys.argv[1] == "eval":
    R = load(sys.argv[2])
    print(len(R), "レース / 重賞", sum(map(is_graded, R)), "/ 中止", sum(len(r["dnf"]) for r in R))
    with ProcessPoolExecutor(4) as ex:
        base = dict(half=540.0, prior=1.0, jprior=0.25, depth=6, long_w=1.0, iters=40)
        for ch in ({}, {"half": 365.0}, {"half": 900.0}, {"prior": 2.0}, {"prior": 0.5}, {"jprior": 0.05}, {"depth": 3}, {"long_w": 2.0}):
            v = evaluate(R, {**base, **ch}, pool=ex)
            print(f"{str(ch):18s} 損失 {v[0]:.3f}（均等 {v[1]:.3f} / オッズ {v[2]:.3f}） 1位が勝つ {v[3]:.0%} 3着内 {v[4]:.0%}（オッズ1位 {v[5]:.0%} / {v[6]:.0%}） {v[7]}レース")
