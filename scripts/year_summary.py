#!/usr/bin/env python3
"""1年分の JRA 全レース（year_results_fetch.py の races.jsonl）から、年末まとめ動画の数字を出す。

出力: <out>.json（動画はここの数字だけを使う。数字を手で書かない）
  jockey_win / jockey_place … 騎手の単勝・複勝を全部100円ずつ買ったときの回収率（騎乗 MIN_RIDES 回以上）
  take            … 武豊の1年（騎乗・勝利・単勝/複勝回収率・一番の高配当・月別）
  odds_band       … 単勝オッズ帯ごとの勝率と単勝・複勝回収率（1倍台を全部買ったら など）
  top_payouts     … 券種ごとの年間最高配当トップ10
  trainer_win / trainer_place … 調教師の単勝・複勝回収率（出走 MIN_STARTS 回以上）
  waku            … 競馬場×芝/ダートごとの枠番別の勝率・複勝率・単勝回収率
  g1              … G1の勝ち馬・騎手・単勝オッズ・単勝配当
  ※ 取消・除外の馬は買えない（返還）ので数えない。複勝は払戻表にある馬番だけが的中。

使い方: python scripts/year_summary.py <races.jsonl> <出力.json>
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

MIN_RIDES = int(__import__("os").environ.get("MIN_RIDES", 300))       # 騎手ランキングに入れる最低騎乗数（少ない騎手の偶然の大当たりを除く）
MIN_STARTS = int(__import__("os").environ.get("MIN_STARTS", 150))      # 調教師
TAKE_ID = "00666"     # netkeiba の武豊の騎手ID
BANDS = [(1.0, 2.0, "1倍台"), (2.0, 3.0, "2倍台"), (3.0, 5.0, "3〜4倍台"), (5.0, 10.0, "5〜9倍台"),
         (10.0, 20.0, "10〜19倍台"), (20.0, 50.0, "20〜49倍台"), (50.0, 100.0, "50〜99倍台"), (100.0, 1e9, "100倍以上")]


def load(path: str) -> list[dict]:
    races = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            races.append(json.loads(line))
    races.sort(key=lambda r: (r["date"], r["race_id"]))
    return races


def pay_map(race: dict, kind: str) -> dict[int, int]:
    out = {}
    for combo, yen, _ in race["payout"].get(kind, []):
        if combo and yen:
            out[int(combo[0])] = int(yen)
    return out


def bets(races):
    """買える（取消・除外でない）出走ごとに、単勝・複勝の払戻を付けて返す"""
    for r in races:
        win, place = pay_map(r, "単勝"), pay_map(r, "複勝")
        for h in r["runners"]:
            if h["pos"] is None and h.get("status") in ("取消", "除外"):
                continue
            if h["odds"] is None:
                continue
            u = h["umaban"]
            yield r, h, win.get(u, 0), place.get(u, 0)


class Acc:
    def __init__(self):
        self.n = self.w = self.p = self.win_yen = self.place_yen = 0
        self.best = None       # 一番の単勝配当

    def add(self, r, h, wy, py):
        self.n += 1
        self.w += 1 if h["pos"] == 1 else 0
        self.p += 1 if py else 0
        self.win_yen += wy
        self.place_yen += py
        if wy and (self.best is None or wy > self.best["yen"]):
            self.best = {"yen": wy, "date": r["date"], "venue": r["venue"], "race_no": r["race_no"],
                         "race_name": r["race_name"], "horse": h["horse"], "odds": h["odds"]}

    def out(self, **kw):
        return dict(kw, rides=self.n, wins=self.w, places=self.p,
                    win_rate=round(100 * self.w / self.n, 1) if self.n else 0,
                    place_rate=round(100 * self.p / self.n, 1) if self.n else 0,
                    win_roi=round(self.win_yen / self.n, 1) if self.n else 0,      # 100円ずつ買って戻る円 = 回収率%
                    place_roi=round(self.place_yen / self.n, 1) if self.n else 0,
                    spent=self.n * 100, win_back=self.win_yen, place_back=self.place_yen, best=self.best)


def ranking(races, key, name, min_n):
    acc, names = defaultdict(Acc), {}
    for r, h, wy, py in bets(races):
        k = h.get(key) or h.get(name)
        if not k:
            continue
        acc[k].add(r, h, wy, py)
        names[k] = h.get(name)
    rows = [a.out(id=k, name=names[k]) for k, a in acc.items() if a.n >= min_n]
    return rows


def main() -> None:
    races = load(sys.argv[1])
    out = {"races": len(races), "first_date": races[0]["date"] if races else "",
           "last_date": races[-1]["date"] if races else "", "min_rides": MIN_RIDES, "min_starts": MIN_STARTS}

    jk = ranking(races, "jockey_id", "jockey", MIN_RIDES)
    out["jockey_win"] = sorted(jk, key=lambda x: -x["win_roi"])
    out["jockey_place"] = sorted(jk, key=lambda x: -x["place_roi"])
    out["jockey_most_wins"] = sorted(jk, key=lambda x: -x["wins"])[:20]

    # 武豊
    t, months = Acc(), defaultdict(Acc)
    for r, h, wy, py in bets(races):
        if h.get("jockey_id") == TAKE_ID:
            t.add(r, h, wy, py)
            months[r["date"][:7]].add(r, h, wy, py)
    out["take"] = t.out(name="武豊")
    out["take"]["months"] = {m: a.out() for m, a in sorted(months.items())}
    out["take"]["graded_wins"] = [
        {"date": r["date"], "race_name": r["race_name"], "grade": r["grade"], "horse": h["horse"], "odds": h["odds"]}
        for r in races if r.get("grade") in ("G1", "G2", "G3")
        for h in r["runners"] if h["pos"] == 1 and h.get("jockey_id") == TAKE_ID]

    # オッズ帯
    band = {b[2]: Acc() for b in BANDS}
    top_choice = Acc()        # レースで単勝オッズが一番低い馬（同じなら馬番の若い方）
    for r, h, wy, py in bets(races):
        for lo, hi, label in BANDS:
            if lo <= h["odds"] < hi:
                band[label].add(r, h, wy, py)
                break
    for r in races:
        live = [h for h in r["runners"] if h["odds"] is not None and not (h["pos"] is None and h.get("status") in ("取消", "除外"))]
        if not live:
            continue
        h = min(live, key=lambda x: (x["odds"], x["umaban"] or 99))
        top_choice.add(r, h, pay_map(r, "単勝").get(h["umaban"], 0), pay_map(r, "複勝").get(h["umaban"], 0))
    out["odds_band"] = [band[b[2]].out(band=b[2]) for b in BANDS]
    out["lowest_odds_horse"] = top_choice.out(label="各レースで単勝オッズが一番低い馬")

    # 最高配当
    tops = {}
    for kind in ("単勝", "複勝", "馬連", "馬単", "ワイド", "3連複", "3連単"):
        rows = []
        for r in races:
            for combo, yen, rk in r["payout"].get(kind, []):
                if yen:
                    names = {str(h["umaban"]): h["horse"] for h in r["runners"]}
                    rows.append({"yen": yen, "combo": combo, "horses": [names.get(c, "") for c in combo],
                                 "date": r["date"], "venue": r["venue"], "race_no": r["race_no"],
                                 "race_name": r["race_name"], "grade": r.get("grade", "")})
        tops[kind] = sorted(rows, key=lambda x: -x["yen"])[:10]
    out["top_payouts"] = tops

    tr = ranking(races, "trainer_id", "trainer", MIN_STARTS)
    out["trainer_win"] = sorted(tr, key=lambda x: -x["win_roi"])
    out["trainer_place"] = sorted(tr, key=lambda x: -x["place_roi"])

    # 枠
    wk = defaultdict(Acc)
    for r, h, wy, py in bets(races):
        if r["surface"] in ("芝", "ダ") and h["waku"]:
            wk[(r["venue"], r["surface"], h["waku"])].add(r, h, wy, py)
    waku = defaultdict(list)
    for (v, s, w), a in sorted(wk.items()):
        waku[f"{v}{'芝' if s == '芝' else 'ダート'}"].append(a.out(waku=w))
    out["waku"] = waku

    out["g1"] = [{"date": r["date"], "race_name": r["race_name"], "venue": r["venue"],
                  "horse": h["horse"], "jockey": h["jockey"], "trainer": h["trainer"], "odds": h["odds"],
                  "rank": h["rank"], "win_yen": pay_map(r, "単勝").get(h["umaban"], 0)}
                 for r in races if r.get("grade") == "G1" for h in r["runners"] if h["pos"] == 1]

    Path(sys.argv[2]).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{out['races']} レース（{out['first_date']}〜{out['last_date']}）")
    print("騎手 単勝回収率 上位:", [(x["name"], x["win_roi"], x["rides"]) for x in out["jockey_win"][:5]])
    print("騎手 複勝回収率 上位:", [(x["name"], x["place_roi"], x["rides"]) for x in out["jockey_place"][:5]])
    print("武豊:", {k: out["take"][k] for k in ("rides", "wins", "win_roi", "place_roi")})
    print("オッズ帯:", [(x["band"], x["win_roi"], x["place_roi"], x["rides"]) for x in out["odds_band"]])
    print("3連単 最高:", out["top_payouts"]["3連単"][:1])
    print("G1:", len(out["g1"]))


if __name__ == "__main__":
    main()
