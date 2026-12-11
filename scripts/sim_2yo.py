#!/usr/bin/env python3
"""2歳重賞（阪神JF・朝日杯FS・ホープフルS など）専用の力の見積もり。

ふだんのモデル（sim_model / sim_learn）は 2歳戦を学習から外している（成長途中で時計の物差しが
古馬と合わないため）。2歳G1は出走馬の成績が 2歳戦だけなので、別の物差しを作る:

1. 物差し（基準タイム）: 2歳の芝のレースの勝ちタイムを
   コース（場所+距離）・馬場・年・月・クラス の回帰で表し、クラスの項を除いた「その時期の
   2歳の標準的な勝ちタイム」を基準にする。各走のスピード値 = (基準 − 走破タイム) を 1600m 換算。
   月の項があるので、6月の新馬戦と11月の重賞を同じ「その時期の2歳」の物差しで比べられる。
2. 手がかり（直近5走まで。出馬表の過去5走ページと同じ範囲にそろえる）:
   スピード値の最高・前走・上位2走平均、重賞での勝ち馬との差、勝ち数、距離経験 など
3. 重み: 過去の 2歳G1/G2（2003〜2025年）の結果で、1〜3着の順番の当たりやすさが最大になるよう学習
   （条件付きロジット。1万回シミュレーションの「力＋運（ガンベル分布）」と同じ形なので、そのまま使える）。
   前半の年で学習 → 後半の年で検証して、当たり具合を報告する

入力: sim/races.json（2歳G1/G2の結果）, sim/horses_cache.json（各馬の成績）
      --apply のとき sim/entries.json と、出走馬の成績（sim/horses_cache.json に入っていること）
出力: sim/2yo_model.json（物差しと重み・検証結果）, --apply で sim/<prefix>_2yo.json（各馬のスコアと内訳）

使い方: python scripts/sim_2yo.py [--apply --prefix 名前]
"""

import json
import math
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import sim_model as sm  # noqa: E402

SIM_DIR = Path("sim")
LAST_N = 5                     # 出馬表の過去5走ページと同じ
TRAIN_TO = 2016                # 2003〜2016 で学習、2017〜2025 で検証
CLS_RANK = {"新馬": 0, "未勝利": 0, "1勝": 1, "OP": 2, "L": 2, "G3": 3, "G2": 4, "G1": 5}
FEATS = ["前走のスピード値", "上位2走の平均", "重賞での勝ち馬との差", "勝ち数", "負け数",
         "今回の距離以上を走った", "スピード値なし"]


def month_bin(date: str) -> str:
    m = int(date[5:7])
    return "6-7" if m <= 7 else str(m)


def two_yo_rows(careers: dict) -> dict:
    """2歳の芝（JRA）の成績だけを馬ごとに取り出す"""
    out = {}
    for hid, rows in careers.items():
        by = sm.birth_year(hid)
        if not by:
            continue
        keep = [r for r in rows if r.get("date") and int(r["date"][:4]) == by + 2]
        if keep:
            out[hid] = sorted(keep, key=lambda r: r["date"])
    return out


class Par2:
    """2歳芝の勝ちタイムの回帰（クラスの項は予測に使わない）"""

    def __init__(self, rows2: dict):
        races = {}
        for rows in rows2.values():
            for r in rows:
                if r["surface"] != "芝" or not r.get("time") or r.get("margin") is None or not r.get("distance"):
                    continue
                races.setdefault(r["race_id"], []).append(r)
        recs = []
        for rid, rs in races.items():
            r0 = rs[0]
            wt = statistics.median(r["time"] - max(r["margin"], 0.0) for r in rs)
            recs.append({"course": f"{r0['venue']}{r0['distance']}", "going": r0["going"][:1] or "良",
                         "year": int(r0["date"][:4]), "month": month_bin(r0["date"]),
                         "cls": sm.race_class(r0["race_name"]), "win": wt, "dist": r0["distance"]})
        # 例の少ないコースは外す（物差しがぶれる）
        cnt = {}
        for r in recs:
            cnt[r["course"]] = cnt.get(r["course"], 0) + 1
        recs = [r for r in recs if cnt[r["course"]] >= 15]
        self.courses = sorted({r["course"] for r in recs})
        self.years = sorted({r["year"] for r in recs})
        self.ref_year = self.years[-1]
        feats = (["c:" + c for c in self.courses] + ["g:" + g for g in sm.GOINGS[1:]]
                 + [f"y:{y}" for y in self.years if y != self.ref_year]
                 + [f"m:{m}" for m in ("8", "9", "10", "11", "12")]
                 + ["cls:" + c for c in ("未勝利", "1勝", "OP", "G3", "G2", "G1")])
        idx = {f: i for i, f in enumerate(feats)}
        k = len(feats)
        ata = [[0.0] * k for _ in range(k)]
        atb = [0.0] * k
        for r in recs:
            xi = self._x(r, idx, with_cls=True)
            # 距離で時計の大きさが違うので 1600m 換算で回帰する（コースの項は距離ごとにあるので形は同じ）
            y = r["win"] * 1600 / r["dist"]
            for i, v in xi.items():
                atb[i] += v * y
                for j, w in xi.items():
                    ata[i][j] += v * w
        for i in range(k):
            ata[i][i] += 1e-3
        self.coef = dict(zip(feats, sm.solve(ata, atb)))
        self.n_races = len(recs)

    def _x(self, r, idx, with_cls):
        xi = {idx["c:" + r["course"]]: 1.0}
        if r["going"] in sm.GOINGS[1:]:
            xi[idx["g:" + r["going"]]] = 1.0
        y = min(max(r["year"], self.years[0]), self.ref_year)
        if y != self.ref_year:
            xi[idx[f"y:{y}"]] = 1.0
        if r["month"] != "6-7":
            xi[idx[f"m:{r['month']}"]] = 1.0
        if with_cls and r["cls"] not in ("新馬",) and f"cls:{r['cls']}" in idx:
            xi[idx["cls:" + r["cls"]]] = 1.0
        return xi

    def fig(self, row: dict) -> float | None:
        """その走のスピード値（秒・1600m換算。大きいほど速い）"""
        if row.get("surface") != "芝" or not row.get("time") or not row.get("distance"):
            return None
        course = f"{row['venue']}{row['distance']}"
        c = self.coef
        if "c:" + course not in c:
            return None
        going = (row.get("going") or "良")[:1]
        y = min(max(int(row["date"][:4]), self.years[0]), self.ref_year)
        par = (c["c:" + course] + c.get("g:" + going, 0.0) + c.get(f"y:{y}", 0.0)
               + c.get(f"m:{month_bin(row['date'])}", 0.0))
        return par - row["time"] * 1600 / row["distance"]


def features(par: Par2, rows: list[dict], date: str, distance: int) -> tuple[list[float], dict]:
    """レース当日より前の直近5走から手がかりを作る。内訳（説明用）も返す"""
    prev = [r for r in rows if r["date"] < date][-LAST_N:]
    figs = [(r, par.fig(r)) for r in prev]
    figs = [(r, f) for r, f in figs if f is not None]
    vals = [f for _, f in figs]
    graded = [r for r in prev if sm.race_class(r["race_name"]) in ("G1", "G2", "G3") and r.get("margin") is not None]
    g_margin = min((r["margin"] for r in graded), default=None)
    last = prev[-1] if prev else None
    info = {"runs": len(prev), "figs": [(r["date"], r["race_name"], round(f, 2)) for r, f in figs],
            "graded": [(r["race_name"], r["pos"], r["margin"]) for r in graded]}
    if not vals:
        return [0.0] * (len(FEATS) - 1) + [1.0], info
    top = sorted(vals, reverse=True)
    x = [vals[-1], statistics.mean(top[:2]),
         # 重賞に出ていない馬は「重賞で勝ち馬から1.5秒差」とみなす（出ていたこと自体が手がかりになるよう）
         -min(max(g_margin, -1.0), 2.0) if g_margin is not None else -1.5,
         float(sum(1 for r in prev if r["pos"] == 1)), float(sum(1 for r in prev if r["pos"] != 1)),
         float(any(r.get("distance", 0) >= distance for r in prev if r.get("surface") == "芝")),
         0.0]
    return x, info


def fit_logit(groups: list[tuple[list[list[float]], list[int]]], l2: float = 0.02, iters: int = 400) -> list[float]:
    """条件付きロジット（1〜3着の順番の当たりやすさ = Plackett-Luce を最大化）。
    groups: [(各馬の手がかり, 着順)]。手がかりはレース内で平均を引いてから使う"""
    k = len(groups[0][0][0])
    w = [0.0] * k
    lr = 0.05
    for it in range(iters):
        grad = [0.0] * k
        for xs, pos in groups:
            order = sorted([i for i, p in enumerate(pos) if p], key=lambda i: pos[i])[:3]
            alive = set(range(len(xs)))
            for i in order:
                s = {j: sum(a * b for a, b in zip(w, xs[j])) for j in alive}
                mx = max(s.values())
                z = sum(math.exp(v - mx) for v in s.values())
                for j in alive:
                    p = math.exp(s[j] - mx) / z
                    for d in range(k):
                        grad[d] -= p * xs[j][d]
                for d in range(k):
                    grad[d] += xs[i][d]
                alive.discard(i)
        n = len(groups)
        w = [wi + lr * (g / n - l2 * wi) for wi, g in zip(w, grad)]
    return w


def evaluate(groups, w) -> dict:
    ll, ll0, hit, top3 = 0.0, 0.0, 0, 0
    for xs, pos in groups:
        s = [sum(a * b for a, b in zip(w, x)) for x in xs]
        mx = max(s)
        z = sum(math.exp(v - mx) for v in s)
        win = next(i for i, p in enumerate(pos) if p == 1)
        ll += s[win] - mx - math.log(z)
        ll0 += -math.log(len(xs))
        best = max(range(len(xs)), key=lambda i: s[i])
        hit += pos[best] == 1
        top3 += (pos[best] or 99) <= 3
    n = len(groups)
    return {"races": n, "logloss": -ll / n, "logloss_uniform": -ll0 / n,
            "top_pick_win": hit / n, "top_pick_top3": top3 / n}


def standardize(groups, mean=None, sd=None):
    allx = [x for xs, _ in groups for x in xs]
    k = len(allx[0])
    if mean is None:
        mean = [statistics.mean(x[d] for x in allx) for d in range(k)]
        sd = [statistics.pstdev(x[d] for x in allx) or 1.0 for d in range(k)]
    out = [([[(x[d] - mean[d]) / sd[d] for d in range(k)] for x in xs], pos) for xs, pos in groups]
    return out, mean, sd


def build_groups(races, rows2, par, cond=None):
    groups, meta = [], []
    for r in races:
        if not r.get("age2") or (cond and not cond(r)):
            continue
        xs, pos = [], []
        for x in r["runners"]:
            if not x.get("horse_id"):
                continue
            f, _ = features(par, rows2.get(x["horse_id"], []), r["date"], r["distance"])
            xs.append(f)
            pos.append(x["pos"])
        if len(xs) >= 6 and any(p == 1 for p in pos):
            groups.append((xs, pos))
            meta.append(r)
    return groups, meta


def main() -> None:
    races = json.loads((SIM_DIR / "races.json").read_text(encoding="utf-8"))
    careers = json.loads((SIM_DIR / "horses_cache.json").read_text(encoding="utf-8"))
    rows2 = two_yo_rows(careers)
    par = Par2(rows2)
    print(f"2歳芝の物差し: {par.n_races}レース・{len(par.courses)}コース（{par.years[0]}〜{par.years[-1]}年）")
    c = par.coef
    print("  月の項（6-7月を0、1600m換算の秒。マイナス=速い）: "
          + ", ".join(f"{m}月 {c[f'm:{m}']:+.2f}" for m in ("8", "9", "10", "11", "12")))
    print("  クラスの項: " + ", ".join(f"{k} {c['cls:' + k]:+.2f}" for k in ("未勝利", "1勝", "OP", "G3", "G2", "G1")))

    groups, meta = build_groups(races, rows2, par)
    tr = [g for g, m in zip(groups, meta) if m["year"] <= TRAIN_TO]
    te = [g for g, m in zip(groups, meta) if m["year"] > TRAIN_TO]
    tr_s, mean, sd = standardize(tr)
    te_s, _, _ = standardize(te, mean, sd)
    w = fit_logit(tr_s)
    ev_tr, ev_te = evaluate(tr_s, w), evaluate(te_s, w)
    # 比べる相手: 前走のスピード値だけで並べた場合
    w1 = fit_logit([([[x[0]] for x in xs], p) for xs, p in tr_s])
    ev_te1 = evaluate([([[x[0]] for x in xs], p) for xs, p in te_s], w1)
    print(f"学習 {ev_tr['races']}レース / 検証 {ev_te['races']}レース")
    for name, ev in (("学習", ev_tr), ("検証", ev_te), ("検証（前走のスピード値だけ）", ev_te1)):
        print(f"  {name}: 勝ち馬の対数損失 {ev['logloss']:.3f}（でたらめ {ev['logloss_uniform']:.3f}）"
              f" / 1位評価の馬が勝つ {ev['top_pick_win']:.0%}・3着以内 {ev['top_pick_top3']:.0%}")
    print("  重み（標準化後）: " + ", ".join(f"{n} {v:+.2f}" for n, v in zip(FEATS, w)))
    # 牝馬限定（阪神JF）だけでの検証
    for label, cond in (("G1", lambda m: m["grade"] == "G1"), ("阪神JF", lambda m: "ジュベナイル" in m["race_name"])):
        sub = [g for g, m in zip(groups, meta) if m["year"] > TRAIN_TO and cond(m)]
        if sub:
            sub_s, _, _ = standardize(sub, mean, sd)
            ev = evaluate(sub_s, w)
            print(f"  検証のうち{label} {ev['races']}レース: 対数損失 {ev['logloss']:.3f}（でたらめ {ev['logloss_uniform']:.3f}）"
                  f" / 1位評価が勝つ {ev['top_pick_win']:.0%}・3着以内 {ev['top_pick_top3']:.0%}")

    # 本番用: 全部の年で学習し直す
    all_s, mean_a, sd_a = standardize(groups)
    w_all = fit_logit(all_s)
    model = {"coef": par.coef, "courses": par.courses, "years": par.years, "mean": mean_a, "sd": sd_a,
             "w": w_all, "feats": FEATS, "eval_train": ev_tr, "eval_test": ev_te, "eval_test_bestfig": ev_te1}
    (SIM_DIR / "2yo_model.json").write_text(json.dumps(model, ensure_ascii=False, indent=1), encoding="utf-8")

    if "--apply" in sys.argv:
        prefix = sys.argv[sys.argv.index("--prefix") + 1] if "--prefix" in sys.argv else "real"
        ent = json.loads((SIM_DIR / "entries.json").read_text(encoding="utf-8"))
        if any(h.get("age") != 2 for h in ent["horses"]):
            print(f"{ent['race_name']} は2歳戦ではないので、2歳モデルは使わない")
            return
        (SIM_DIR / f"{prefix}_2yo_model.json").write_text(json.dumps(model, ensure_ascii=False, indent=1), encoding="utf-8")
        d = ent["date"].replace("-", "")
        date = f"{d[:4]}-{d[4:6]}-{d[6:]}"
        out = {}
        for h in ent["horses"]:
            rows = sorted(careers.get(h["horse_id"], []), key=lambda r: r["date"])
            x, info = features(par, rows, date, ent["distance"])
            xs = [(v - m) / s for v, m, s in zip(x, mean_a, sd_a)]
            score = sum(a * b for a, b in zip(w_all, xs))
            out[h["horse"]] = {"horse_id": h["horse_id"], "score": score, "x": dict(zip(FEATS, x)),
                               "contrib": dict(zip(FEATS, [a * b for a, b in zip(w_all, xs)])), **info}
        mu = statistics.mean(v["score"] for v in out.values())
        for v in out.values():
            v["score"] -= mu
        z = sum(math.exp(v["score"]) for v in out.values())
        print(f"\n{ent['race_name']}（{len(out)}頭）: スコア順（勝つ見込みは1万回シミュレーション前の目安）")
        for name, v in sorted(out.items(), key=lambda t: -t[1]["score"]):
            top = sorted(v["contrib"].items(), key=lambda t: -abs(t[1]))[:3]
            print(f"  {name:<12} {v['score']:+.2f}  {math.exp(v['score']) / z:5.1%}  走数{v['runs']} "
                  f"上位2走{v['x']['上位2走の平均']:+.2f} 前走{v['x']['前走のスピード値']:+.2f} "
                  + " / ".join(f"{k} {c:+.2f}" for k, c in top))
        (SIM_DIR / f"{prefix}_2yo.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
