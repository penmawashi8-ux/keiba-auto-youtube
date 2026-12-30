#!/usr/bin/env python3
"""JRA平地G1の騎手の年間成績を1984年から数える。使い方: g1_jockey_records.py <g1guide_*.jsonl と g1hist_*.jsonl と races.jsonl ...>"""
import json
import re
import sys
from collections import Counter, defaultdict

D, C, X, seen, odd = defaultdict(Counter), Counter(), Counter(), set(), []
WIN = defaultdict(set)
for f in sys.argv[1:]:
    for line in open(f, encoding="utf-8"):
        r = json.loads(line)
        if "rows" in r:                       # G1ガイド（1984〜2007年）
            y = r["year"]
            if re.search(r"中山大障害|中山グランドジャンプ|大障害", r["title"]):
                continue
            rs = [(re.match(r"\d+", x[0]), x[6]) for x in r["rows"] if len(x) >= 13 and x[0] != "着順"]
            rs = [(int(m.group()) if m else None, j) for m, j in rs]
            name, key = r["title"], (y, r["title"])
        else:                                 # netkeiba（2008年〜）
            if r["grade"] != "G1" or r["surface"] == "障":
                continue
            y, name, key = int(r["race_id"][:4]), r["race_name"], r["race_id"]
            rs = [(h["pos"], h["jockey_id"] or h["jockey"]) for h in r["runners"]]
            for h in r["runners"]:
                X[(h["jockey_id"], h["jockey"])] += 1
        if key in seen:
            continue
        seen.add(key)
        C[y] += 1
        if sum(p == 2 for p, _ in rs) != 1:
            odd.append((y, name, [q for q in rs if q[0] in (1, 2)]))
        for p, j in rs:
            if p:
                D[(y, j)][min(p, 4)] += 1
                if p == 1:
                    WIN[j].add(y)
nm = {i: n for (i, n), _ in sorted(X.items(), key=lambda t: t[1])}
show = lambda k, c: f"{k[0]} {nm.get(k[1], k[1])} {c[1]}-{c[2]}-{c[3]}-{c[4]}"
print("レース数", dict(sorted(C.items())), "計", sum(C.values()))
print("2着が1頭でないレース", odd)
print("年間2着", [show(k, c) for k, c in sorted(D.items(), key=lambda t: -t[1][2])[:12]])
print("0勝の年の2着", [show(k, c) for k, c in sorted(((k, c) for k, c in D.items() if not c[1]), key=lambda t: -t[1][2])[:10]])
print("川田のG1勝利年", sorted(WIN["01088"]))
