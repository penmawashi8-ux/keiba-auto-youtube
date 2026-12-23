#!/usr/bin/env python3
"""G1 の全頭診断用に、登録馬全頭のプロフィールと全戦績を集めて数字にする（動画はここの数字だけを使う）。

入力: data/allhorse/<名前>.json  {"prefix", "race_name", "race_id", "venue", "surface", "distance", "turn"}
使うページ:
  - 出馬表の過去5走（race.netkeiba.com/race/shutuba_past.html）… 登録馬・騎手・枠・馬番・血統（race_trend_parse.py）
  - 馬のページ（db.sp.netkeiba.com/horse/<id>/）… プロフィールと全戦績（PC版の db.netkeiba.com は 403 になる）
出力: sim/<prefix>_allhorse.json
  horses: [{horse, horse_id, waku, umaban, jockey, sex, age, kinryo, sire, dam, damsire, owner, trainer, breeder,
            prize, birthday, name_meaning, record, runs: [...],
            stats: {all, g1, graded, course, distance, turn, this_race, jockey_combo, last3, best_g1, days}}]
  ※ 着順の集計は [1着, 2着, 3着, 4着以下] の数。「人気」は台本で使わない（odds のみ持つ）
使い方: python scripts/allhorse_fetch.py data/allhorse/arima2026.json
"""

import json
import re
import sys
import time
from datetime import date
from pathlib import Path

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).parent))
import race_trend_parse as rp  # noqa: E402

SIM = Path("sim")
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
PAST = "https://race.netkeiba.com/race/shutuba_past.html?race_id={}"
HORSE = "https://db.sp.netkeiba.com/horse/{}/"
RIGHT = {"中山", "阪神", "京都", "札幌", "函館", "福島", "小倉"}
LEFT = {"東京", "新潟", "中京"}
JRA = RIGHT | LEFT


def get(url: str) -> str:
    for k in range(4):
        try:
            r = requests.get(url, headers=UA, timeout=30)
            if r.status_code == 200:
                r.encoding = "utf-8" if "utf" in (r.headers.get("content-type", "").lower()) else r.apparent_encoding
                return r.text
            print(f"  HTTP {r.status_code}: {url}")
            if r.status_code == 403 and k >= 1:
                break
        except requests.RequestException as e:
            print(f"  通信エラー: {e}")
        time.sleep(5 * (k + 1))
    return ""


def num(x: str):
    x = (x or "").replace(",", "").strip()
    try:
        return float(x) if "." in x else int(x)
    except ValueError:
        return None


def parse_horse(html: str) -> dict:
    s = BeautifulSoup(html, "html.parser")
    prof = {}
    dt = s.find("table", id="DetailTable")
    if dt:
        for tr in dt.find_all("tr"):
            c = tr.find_all(["th", "td"])
            if len(c) >= 2:
                prof[re.sub(r"\s+", "", c[0].get_text())] = re.sub(r"\s+", " ", c[1].get_text(" ", strip=True))
    rec = ""
    for t in s.find_all("table"):
        tx = re.sub(r"\s+", "", t.get_text())
        if tx.startswith("通算成績"):
            rec = tx.removeprefix("通算成績")
    idx = s.find("table", class_="table_fixed_index")
    body = s.find("table", class_="table_slide_body")
    runs = []
    if idx and body:
        irows = idx.find_all("tr")[1:]
        brows = body.find_all("tr")
        heads = [re.sub(r"\s+", "", c.get_text()) for c in brows[0].find_all(["th", "td"])]
        col = {}
        for i, h in enumerate(heads):
            for key in ("着順", "騎手", "斤量", "オッズ", "頭数", "枠番", "馬番", "距離", "馬場", "タイム", "着差", "通過", "上り",
                        "馬体重", "勝ち馬（2着馬)", "賞金"):
                if h == key and key not in col:
                    col[key] = i
        for ir, br in zip(irows, brows[1:]):
            itx = ir.get_text(" ", strip=True)
            a = ir.find("a", href=re.compile(r"race/(\d{12})"))
            rid = re.search(r"race/(\d{12})", a["href"]).group(1) if a else ""
            m = re.match(r"(\d\d)/(\d\d)/(\d\d)\s*(\S+?)\s*(\d+)R?\s*(.*)", itx)
            cells = [c.get_text(" ", strip=True) for c in br.find_all(["th", "td"])]

            def c(k):
                i = col.get(k)
                return cells[i] if i is not None and i < len(cells) else ""
            dist = re.match(r"(芝|ダ|障)(\d+)", c("距離"))
            name = m.group(6) if m else itx
            grade = next((g for g in ("GI", "GII", "GIII", "G1", "G2", "G3") if re.search(rf"\b{g}\b|{g}$", name)), "")
            grade = {"G1": "GI", "G2": "GII", "G3": "GIII"}.get(grade, grade)
            runs.append({
                "date": f"20{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else "",
                "venue": re.sub(r"\d.*", "", m.group(4)) if m else "",
                "race_id": rid, "race": re.sub(r"\s*(GIII|GII|GI|G3|G2|G1|L|OP)$", "", name).strip(), "grade": grade,
                "pos": num(c("着順")), "pos_raw": c("着順"), "jockey": c("騎手"), "kinryo": num(c("斤量")),
                "odds": num(c("オッズ")), "field": num(c("頭数")), "waku": num(c("枠番")), "umaban": num(c("馬番")),
                "surface": dist.group(1) if dist else "", "distance": int(dist.group(2)) if dist else None,
                "going": c("馬場"), "time": c("タイム"), "margin": num(c("着差")), "passing": c("通過"),
                "last3f": num(c("上り")), "body": c("馬体重"), "winner": c("勝ち馬（2着馬)"), "prize": num(c("賞金")),
            })
    return {"profile": prof, "record": rec, "runs": runs}


def load_results(paths) -> dict:
    """year<年>_races.jsonl（year_results_fetch.py）から {horse_id: [出走, ...]}（新しい順）"""
    by = {}
    for p in paths:
        for line in Path(p).read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            g = {"G1": "GI", "G2": "GII", "G3": "GIII"}.get(r.get("grade", ""), "")
            for h in r["runners"]:
                if not h.get("horse_id"):
                    continue
                by.setdefault(h["horse_id"], []).append({
                    "date": r["date"], "venue": r["venue"], "race_id": r["race_id"], "race": r["race_name"] or f"{r['race_no']}R",
                    "grade": g, "pos": h["pos"], "pos_raw": h.get("status") or str(h["pos"]), "jockey": h["jockey"],
                    "kinryo": h["weight"], "odds": h["odds"], "field": r["n"], "waku": h["waku"], "umaban": h["umaban"],
                    "surface": r["surface"], "distance": r["distance"], "going": r["going"], "time": "", "margin": None,
                    "passing": "", "last3f": h["last3f"], "body": "", "winner": "", "prize": None})
    for v in by.values():
        v.sort(key=lambda x: x["date"], reverse=True)
    return by


def overseas_from_past(e: dict, have: set) -> list[dict]:
    """過去5走のうち、JRA の結果ファイルにない海外のレース（凱旋門賞など）"""
    out = []
    for x in e.get("past", []):
        if x.get("kind") == "JRA" or x["date"] in have:
            continue
        from race_trend import RACE_FULL
        out.append({"date": x["date"], "venue": x.get("venue") or x.get("place", ""), "race_id": "",
                    "race": RACE_FULL.get(x["name"], x["name"]),
                    "grade": x.get("grade", ""), "pos": x.get("pos"), "pos_raw": str(x.get("pos")), "jockey": x.get("jockey", ""),
                    "kinryo": None, "odds": None, "field": x.get("field"), "waku": None, "umaban": x.get("gate"),
                    "surface": x.get("surface", ""), "distance": x.get("distance"), "going": "", "time": "", "margin": x.get("margin"),
                    "passing": x.get("passing", ""), "last3f": x.get("last3f"), "body": "", "winner": "", "prize": None,
                    "overseas": True})
    return out


def tally(runs) -> list[int]:
    t = [0, 0, 0, 0]
    for r in runs:
        p = r["pos"]
        if not isinstance(p, int):
            continue
        t[min(p, 4) - 1] += 1
    return t


def stats(runs, cfg, jockey: str) -> dict:
    ok = [r for r in runs if isinstance(r["pos"], int)]
    g1 = [r for r in ok if r["grade"] == "GI"]
    d0 = cfg["distance"]
    out = {
        "all": tally(ok),
        "g1": tally(g1),
        "g1_wins": [f"{r['date'][:4]} {r['race']}" for r in g1 if r["pos"] == 1],
        "graded": tally([r for r in ok if r["grade"] in ("GI", "GII", "GIII")]),
        "course": tally([r for r in ok if r["venue"] == cfg["venue"] and r["surface"] == cfg["surface"]]),
        "distance": tally([r for r in ok if r["surface"] == cfg["surface"] and r["distance"] and abs(r["distance"] - d0) <= 100]),
        "long": tally([r for r in ok if r["surface"] == cfg["surface"] and (r["distance"] or 0) >= d0 - 100]),
        "turn": tally([r for r in ok if r["venue"] in (RIGHT if cfg["turn"] == "右" else LEFT)]),
        "overseas": tally([r for r in ok if r.get("overseas")]),
        "this_race": [{"year": r["date"][:4], "pos": r["pos"]} for r in ok if r["race"].startswith(cfg["race_name"])],
        "jockey_combo": tally([r for r in ok if jockey and r["jockey"] and (r["jockey"] in jockey or jockey in r["jockey"])]),
        "last3": [{"race": r["race"], "pos": r["pos"], "date": r["date"]} for r in ok[:3]],
        "best_g1": min((r["pos"] for r in g1), default=None),
    }
    if ok and ok[0]["date"]:
        y, m, d = map(int, ok[0]["date"].split("-"))
        out["days"] = (date.fromisoformat(cfg["race_date"]) - date(y, m, d)).days
    return out


def main() -> None:
    cfg = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    SIM.mkdir(exist_ok=True)
    html = get(PAST.format(cfg["race_id"]))
    if not html:
        raise SystemExit("出馬表（過去5走）が取れない")
    (SIM / f"{cfg['prefix']}_shutuba_past.html").write_text(html, encoding="utf-8")
    entries = rp.parse(html)
    print(f"登録 {len(entries)} 頭")
    import glob
    res_files = sorted(glob.glob("year*_races.jsonl")) + sorted(glob.glob(str(SIM / "year*_races.jsonl")))
    by = load_results(res_files) if res_files else {}
    print(f"レース結果ファイル: {res_files}（{len(by)}頭分）")
    horses, blocked = [], False
    for e in entries:
        h = "" if blocked else get(HORSE.format(e["horse_id"]))
        time.sleep(1.5)
        if h:
            (SIM / f"{cfg['prefix']}_horse_{e['horse_id']}.html").write_text(h, encoding="utf-8")
            p = parse_horse(h)
        else:
            blocked = True        # 1頭目で 403 なら、あとは馬ページを取りにいかない
            runs = by.get(e["horse_id"], [])
            runs = sorted(runs + overseas_from_past(e, {r["date"] for r in runs}), key=lambda x: x["date"], reverse=True)
            t = tally([r for r in runs if isinstance(r["pos"], int)])
            p = {"profile": {}, "record": f"{sum(t)}戦{t[0]}勝[{t[0]}-{t[1]}-{t[2]}-{t[3]}]（JRA結果ファイル＋海外）", "runs": runs,
                 "source": "results"}
        pf = p["profile"]
        row = {k: e.get(k) for k in ("horse", "horse_id", "waku", "umaban", "jockey", "sex", "age", "kinryo", "sire", "dam",
                                     "damsire", "trainer", "style")}
        row.update({"owner": pf.get("馬主", ""), "breeder": pf.get("生産者(産地)", pf.get("生産者", "")),
                    "prize": pf.get("中央獲得賞金", ""), "birthday": pf.get("生年月日", ""),
                    "name_meaning": pf.get("馬名の意味", ""), "main_wins": pf.get("主な勝ち鞍", ""),
                    "profile": pf, "record": p["record"], "runs": p["runs"], "source": p.get("source", "horse_page")})
        row["stats"] = stats(p["runs"], cfg, e.get("jockey") or "")
        horses.append(row)
        s = row["stats"]
        print(f"  {row['horse']:<10} {p['record']:<14} G1{s['g1']} 中山芝{s['course']} 距離{s['distance']} 戦績{len(p['runs'])}件")
    out = {k: cfg[k] for k in ("prefix", "race_name", "race_id", "race_date", "venue", "surface", "distance", "turn")}
    out["fetched"] = time.strftime("%Y-%m-%d %H:%M")
    out["waku_known"] = all(h.get("waku") for h in horses)
    out["horses"] = horses
    (SIM / f"{cfg['prefix']}_allhorse.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"保存: sim/{cfg['prefix']}_allhorse.json（{len(horses)}頭・枠{'確定' if out['waku_known'] else '未確定'}）")


if __name__ == "__main__":
    main()
