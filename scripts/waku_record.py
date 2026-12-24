#!/usr/bin/env python3
"""過去レースの枠ごとの成績 [1着, 2着, 3着, 着外] を、保存済みの出馬表ページと結果から数える。
使い方: python scripts/waku_record.py data/race_trend/<レース>.json 出馬表ページのフォルダ races_cache.json 出力.json [年間結果のフォルダ（検算用）]"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import race_trend_parse as rp  # noqa: E402

cfg, hdir, cache, out = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), Path(sys.argv[2]), json.loads(Path(sys.argv[3]).read_text(encoding="utf-8")), Path(sys.argv[4])
rec = {w: [0, 0, 0, 0] for w in range(1, 9)}
hist = []
for rid in cfg["past_ids"]:
    pos = {r["horse_id"]: (r["pos"] or 99) for r in cache[rid]["runners"]}
    rows = [(pos[h["horse_id"]], h["waku"], h["umaban"], h["horse"]) for h in rp.parse((hdir / f"trend_html_{rid}.html").read_text(encoding="utf-8")) if h["horse_id"] in pos]
    assert len(rows) == len(pos), (rid, len(rows), len(pos))
    if len(sys.argv) > 5 and (p := Path(sys.argv[5]) / f"{rid[:4]}.jsonl").exists():      # 年間結果と突き合わせ
        r = next(json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if rid in x)
        assert sorted((x["pos"] or 99, x["waku"], x["umaban"], x["horse"]) for x in r["runners"]) == sorted(rows), rid
        print(rid, "年間結果と一致")
    for p_, w, _u, _h in rows:
        rec[w][min(p_, 4) - 1] += 1
    hist.append({"year": int(rid[:4]), "top3": [{"pos": a, "waku": w, "umaban": u, "horse": h} for a, w, u, h in sorted(rows)[:3]]})
    print(rid[:4], len(rows), sorted(rows)[:3])
assert sum(v[0] for v in rec.values()) == len(cfg["past_ids"])
out.write_text(json.dumps({"n_years": len(cfg["past_ids"]), "from": hist[0]["year"], "to": hist[-1]["year"], "waku": rec, "history": hist}, ensure_ascii=False, indent=1), encoding="utf-8")
for w, v in rec.items():
    print(f"{w}枠 {'-'.join(map(str, v))}  計{sum(v)}")
