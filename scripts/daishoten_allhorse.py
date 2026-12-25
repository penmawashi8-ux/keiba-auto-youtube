#!/usr/bin/env python3
"""東京大賞典の全頭解説用データを作る（枠の成績・過去10年の勝ち馬が全員満たした5条件・各馬の判定と成績）。
入力: data/tokyo_daishoten/{past10,past_runners,horses,card}.json   出力: data/allhorse/tokyo2026_{data,waku,conds}.json"""
import json
import re
from pathlib import Path

D, OUT = Path("data/tokyo_daishoten"), Path("data/allhorse")
load = lambda n: json.loads((D / f"{n}.json").read_text(encoding="utf-8"))      # noqa: E731


def dirt(r):       # 芝は "芝1700" のように書かれている
    return not str(r["dist"]).startswith("芝")


def dist(r):
    return int(re.sub(r"\D", "", str(r["dist"])) or 0)


def finished(h, before):
    return sorted([r for r in h["runs"] if r["date"] < before and isinstance(r["pos"], int)], key=lambda r: r["date"], reverse=True)


CONDS = [("waku", "3〜7枠"), ("prev6", "前走6着以内"), ("win2000", "ダート2000m以上で勝ちあり"), ("win5", "近5走で1着あり"), ("age7", "7歳以下")]


def judge(waku, age, rs):
    return [3 <= waku <= 7, bool(rs) and rs[0]["pos"] <= 6, any(r["pos"] == 1 and dirt(r) and dist(r) >= 2000 for r in rs),
            any(r["pos"] == 1 for r in rs[:5]), age <= 7]


def cnt(rs):
    c = [0] * 4
    for r in rs:
        c[min(r["pos"], 4) - 1] += 1
    return c


def main():
    past, runners = load("past10"), {h["code"]: h for h in load("past_runners")}
    rows, waku = [], {str(k): [0] * 4 for k in range(1, 9)}
    for r in past:
        for x in r["rows"]:
            if not isinstance(x["pos"], int):
                continue
            waku[str(x["waku"])][min(x["pos"], 4) - 1] += 1
            rows.append((x["pos"], judge(x["waku"], int(re.search(r"\d+", x["sexage"])[0]), finished(runners[x["code"]], r["date"]))))
    conds = []
    for k, (key, lab) in enumerate(CONDS):
        ng = [p for p, j in rows if not j[k]]
        assert all(p != 1 for p in ng), lab
        conds.append({"key": key, "label": lab, "uns_n": len(ng), "uns_top3": sum(p <= 3 for p in ng)})
    full = [p for p, j in rows if all(j)]
    card, H = load("card"), {h["name"]: h for h in load("horses")}
    res = []
    for c in card["rows"]:
        h = H[c["name"]]
        rs = finished(h, card["date"])
        res.append({"waku": c["waku"], "umaban": c["num"], "horse": c["name"], "sex": h["sex"], "age": h["age"], "jockey": c["jockey"],
                    "checks": judge(c["waku"], h["age"], rs), "all": cnt(rs), "ohi": cnt([r for r in rs if r["venue"] == "大井"]),
                    "ohi2000": cnt([r for r in rs if r["venue"] == "大井" and dist(r) == 2000 and dirt(r)]),
                    "d2000up": cnt([r for r in rs if dirt(r) and dist(r) >= 2000]), "prev": f"{rs[0]['date']} {rs[0]['race']} {rs[0]['pos']}着"})
    w = lambda n, v: (OUT / f"tokyo2026_{n}.json").write_text(json.dumps(v, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")   # noqa: E731
    w("waku", {"n_years": 10, "from": 2016, "to": 2025, "waku": waku})
    w("conds", {"n_runners": len(rows), "full": cnt([{"pos": p} for p in full]), "conditions": conds})
    w("data", res)
    print(len(rows), "頭 / 5つ全部満たした馬:", cnt([{"pos": p} for p in full]))
    for c in conds:
        print(c)
    for h in res:
        print(h["waku"], h["umaban"], h["horse"], sum(h["checks"]), "".join("○" if v else "×" for v in h["checks"]), "全", h["all"], "大井", h["ohi"], "大井2000", h["ohi2000"], "ダ2000+", h["d2000up"], h["prev"])


if __name__ == "__main__":
    main()
