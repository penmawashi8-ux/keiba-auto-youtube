#!/usr/bin/env python3
"""枠順確定版ショートの入力（data/story/arima_final.json）を作る。
使い方: python scripts/make_arima_final.py 集計済みtrend.json JRA公式の出馬表.html
過去10年の数字は race_trend.py の集計のまま。今年の出走馬・枠・前走着順は JRA 公式の出馬表で確かめる"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import sim_jra as sj  # noqa: E402

SAY = {"prev_g1": "前走がGIだった馬", "prev_top5": "その前走で5着以内", "graded_win5": "直近5走で重賞勝ち", "age3to5": "3歳から5歳"}
t = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
ent, careers = sj.parse(Path(sys.argv[2]).read_text(encoding="utf-8"), "202606050811", "20261227")
assert ent["drawn"] and len(ent["horses"]) == 16, len(ent["horses"])
E = {h["horse"]: h for h in ent["horses"]}
cur = {h["horse"]: h for h in t["current"]}
assert set(E) <= set(cur), set(E) - set(cur)
for n, h in E.items():                                         # 前走の着順が JRA の表と合うか
    jra = max(careers[h["horse_id"]], key=lambda r: r["date"], default=None)
    print(h["waku"], h["umaban"], n, h["jockey"], "| 集計", cur[n]["prev"], cur[n]["prev_pos"], "| JRA", jra and (jra["race_name"], jra["pos"]))
alive = list(E)
for c in t["conditions"]:
    if c["key"] == "waku1to6":
        out = [n for n in alive if E[n]["waku"] >= 7]
        c["out_info"] = [{"horse": n, "waku": E[n]["waku"], "umaban": E[n]["umaban"]} for n in out]
        c["pending"] = False
    else:
        dead = {n for x in t["conditions"][:t["conditions"].index(c) + 1] for n in x["out_now"]}
        out = [n for n in alive if n in dead]
        c["say"] = SAY[c["key"]]
    alive = [n for n in alive if n not in out]
    c["out_now"], c["alive_now"] = out, alive
    assert c["win_ok"] == c["win_n"] == 10 and c["uns_win"] == 0
    print(c["label"], "外れる", out, "残り", len(alive))
S = {h["horse"]: h for h in t["survivors"]}
sv = [{**S[n], "waku": E[n]["waku"], "umaban": E[n]["umaban"], "jockey": E[n]["jockey"]} for n in sorted(alive, key=lambda n: E[n]["umaban"])]
cfg = json.loads(Path("data/race_trend/arima2026_枠順確定.json").read_text(encoding="utf-8")) if Path("data/race_trend/arima2026_枠順確定.json").exists() else \
    json.loads(next(p for p in Path("data/race_trend").glob("arima2026*.json")).read_text(encoding="utf-8"))
ph = cfg["photos"]
d = {"prefix": "arima2026_waku", "race_name": "有馬記念", "year": 2026, "when": "12月27日（日）中山 15時40分", "n_years": 10,
     "n_current": 16, "n_runners": t["n_runners"], "past": t["past"], "conditions": t["conditions"], "survivors": sv,
     "photos": {"title": ph["レガレイラ"], **{h["horse"]: ph[h["horse"]] for h in sv}}}
Path("data/story/arima_final.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
print([h["horse"] for h in sv])
