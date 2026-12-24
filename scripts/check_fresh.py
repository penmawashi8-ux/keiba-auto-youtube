#!/usr/bin/env python3
"""出走馬の成績が最新か確かめる。年間結果（sim/year*_races.jsonl）にある JRA のレースが成績キャッシュに無ければ失敗にする。

netkeiba が 403 のとき、古い成績のまま計算して「前走」を間違えた動画を作らないための確認。
使い方: python scripts/check_fresh.py（sim/entries.json と sim/horses_cache.json を見る）
"""
import json
import sys
from pathlib import Path

ent = json.loads(Path("sim/entries.json").read_text(encoding="utf-8"))
cache = json.loads(Path("sim/horses_cache.json").read_text(encoding="utf-8"))
last = {}
for p in sorted(Path("sim").glob("year*_races.jsonl")):
    for line in p.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r["date"] >= ent["date"]:
            continue
        for x in r["runners"]:
            if x["pos"] and r["date"] >= last.get(x["horse_id"], ("",))[0]:
                last[x["horse_id"]] = (r["date"], r["race_name"], x["pos"])
if not last:
    sys.exit("年間結果が無いので、成績が最新か確かめられない")
bad = 0
for h in ent["horses"]:
    rows = [r for r in cache.get(h["horse_id"], []) if r.get("pos") and r["date"] < ent["date"]]
    have = max(((r["date"], r["race_name"], r["pos"]) for r in rows), default=("", "なし", ""))
    want = last.get(h["horse_id"], ("", "", ""))
    ng = have[0] < want[0]
    bad += ng
    print(f"{'古い' if ng else 'OK  '} {h['horse']}: 前走 {have[0]} {have[1]} {have[2]}着" + (f" ← 正しくは {want[0]} {want[1]} {want[2]}着" if ng else ""))
if bad:
    sys.exit(f"{bad}頭の成績が古い。このまま動画を作らない")
