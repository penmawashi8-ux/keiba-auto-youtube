#!/usr/bin/env python3
"""全頭診断のデータを、保存済みの年間結果（year*_races.jsonl）と JRA 公式の出馬表から作る（netkeiba が使えないとき用）。
使い方: python scripts/allhorse_local.py 年間結果のフォルダ 出馬表.html RACE_ID YYYYMMDD 会場 出力.json
海外・地方のレースは年間結果に無いので、JRA の出馬表（近4走）にあるものだけ足す。勝ち鞍の数は JRA のレースだけ"""
import json
import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).parent))
import sim_jra as sj  # noqa: E402

RIGHT = {"中山", "阪神", "京都", "札幌", "函館", "福島", "小倉"}


def cnt(rs):
    p = [r["pos"] for r in rs if r["pos"]]
    return [sum(x == 1 for x in p), sum(x == 2 for x in p), sum(x == 3 for x in p), sum(1 for r in rs if not r["pos"] or r["pos"] > 3)]


def jkey(s: str) -> str:
    import unicodedata
    return re.sub(r"[.▲△☆★◇・ ]", "", unicodedata.normalize("NFKC", s))


def past4(html: str) -> dict:
    """JRA の出馬表の近4走（海外も入る）"""
    out = {}
    for tr in BeautifulSoup(html, "html.parser").select("tr"):
        nm = tr.select_one("td.horse .name")
        if not nm:
            continue
        for i in nm.select(".horse_icon"):
            i.decompose()
        rows = []
        for td in tr.select("td.past"):
            g = lambda q: (td.select_one(q).get_text("", strip=True) if td.select_one(q) else "")
            if not g(".date"):
                continue
            d = re.findall(r"\d+", g(".date"))
            gr = td.select_one(".grade_icon img")
            rows.append({"date": f"{d[0]}-{int(d[1]):02d}-{int(d[2]):02d}", "venue": g(".rc"), "race": g(".race_line .name"),
                         "grade": gr["alt"].replace("Ⅰ", "I").replace("Ⅱ", "II").replace("Ⅲ", "III") if gr else "", "place": g(".place_line .place"),
                         "n": g(".place_line .max"), "jockey": g(".info_line1 .jockey"), "dist": g(".dist"), "cond": g(".condition"),
                         "f3": g(".f3")})
        out[nm.get_text(strip=True)] = rows
    return out


def main():
    ydir, html, rid, ymd, venue, out = Path(sys.argv[1]), sys.argv[2], *sys.argv[3:7]
    ent, careers = sj.parse(Path(html).read_text(encoding="utf-8"), rid, ymd)
    p4 = past4(Path(html).read_text(encoding="utf-8"))
    E = {h["horse"]: h for h in ent["horses"]}
    runs = {n: [] for n in E}
    for p in sorted(ydir.glob("*.jsonl")):
        for line in p.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r["race_id"] == rid:
                continue
            for x in r["runners"]:
                if x["horse"] in runs and x["status"] not in ("取", "除", "取消", "除外"):
                    runs[x["horse"]].append({k: r[k] for k in ("date", "venue", "race_name", "grade", "surface", "distance", "going", "n")}
                                            | {k: x[k] for k in ("pos", "waku", "umaban", "jockey", "odds", "last3f", "sexage")})
    res = []
    for n, h in E.items():
        rs = sorted(runs[n], key=lambda r: r["date"])
        have = {r["date"] for r in rs}
        extra = [r for r in p4[n] if r["date"] not in have]
        res.append({**{k: h.get(k) for k in ("waku", "umaban", "horse", "jockey", "weight", "sexage", "age", "sex", "trainer", "sire", "coat")},
                    "jra": cnt(rs), "venue": cnt([r for r in rs if r["venue"] == venue]),
                    "d2500": cnt([r for r in rs if r["distance"] == 2500 and r["surface"] == "芝"]),
                    "long": cnt([r for r in rs if r["distance"] >= 2400 and r["surface"] == "芝"]),
                    "right": cnt([r for r in rs if r["venue"] in RIGHT]),
                    "g1": cnt([r for r in rs if r["grade"] == "G1"]),
                    "g_wins": [f"{r['date'][:4]}年 {r['race_name']}({r['grade']})" for r in rs if r["pos"] == 1 and r["grade"] in ("G1", "G2", "G3")],
                    "with_jockey": cnt([r for r in rs if jkey(r["jockey"]) and any(jkey(a).startswith(jkey(r["jockey"])) for a in (h["jockey"], h["jockey"].split(".")[-1]))]),
                    "last": rs[-6:], "outside": extra, "past4": p4[n]})
    Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in res:
        print(r["waku"], r["umaban"], r["horse"], r["sex"], r["age"], r["jockey"], "| JRA", r["jra"], venue, r["venue"], "2500", r["d2500"], "2400+", r["long"], "右", r["right"], "GI", r["g1"], "騎手", r["with_jockey"], r["g_wins"])
        print("    ", " / ".join(f"{x['date'][2:]} {x['race_name']} {x['pos']}着({x['jockey']})" for x in r["last"][-5:]), "| 他:", [(x["date"], x["race"], x["place"]) for x in r["outside"]])


if __name__ == "__main__":
    main()
