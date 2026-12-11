#!/usr/bin/env python3
"""出馬表の「過去5走」ページ（race.netkeiba.com/race/shutuba_past.html）から、出走馬の成績を作る。

db.netkeiba.com（馬の成績ページ）が GitHub Actions から 403 で取れなくなったための代わり。
直近5走しか載っていないが、2歳戦なら全成績がほぼ入る。sim_fetch_horses.py と同じ形の成績行にして
sim/horses_cache.json の出走馬の分を置き換える（ページに載っていない古い成績は残す）。

使い方: python scripts/sim_shutuba_past.py レースID [保存済みのHTML]
"""

import json
import re
import sys
from pathlib import Path

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).parent))
from sim_fetch import JRA_VENUES, get, parse_time, to_float  # noqa: E402

SIM_DIR = Path("sim")
CACHE = SIM_DIR / "horses_cache.json"
URL = "https://race.netkeiba.com/race/shutuba_past.html?race_id={race_id}"
GRADE_SUFFIX = {"GI": "(GI)", "GII": "(GII)", "GIII": "(GIII)", "L": "(L)", "JpnI": "(GI)", "JpnII": "(GII)",
                "JpnIII": "(GIII)", "1勝": "1勝クラス", "2勝": "2勝クラス", "3勝": "3勝クラス"}


def parse_cell(td) -> dict | None:
    m_id = re.search(r"(\d{12})", td.get("id", "")) or None
    d1 = td.select_one(".Data01")
    if not d1 or not m_id:
        return None
    spans = d1.find_all("span")
    m = re.match(r"(\d{4})\.(\d{2})\.(\d{2})\s*(\S+)", spans[0].get_text(" ", strip=True)) if spans else None
    if not m:
        return None
    venue = next((v for v in JRA_VENUES if v in m.group(4)), "")
    if not venue:
        return None   # 海外・地方は対象外（馬の成績ページから作るときと同じ）
    num = td.select_one(".Num")
    pos = num.get_text(strip=True) if num else ""
    a = td.select_one(".Data02 a")
    grade = ""
    if a:
        sp = a.find("span")
        grade = sp.get_text(strip=True) if sp else ""
        if sp:
            sp.extract()
        name = a.get_text(" ", strip=True)
    else:
        name = td.select_one(".Data02").get_text(" ", strip=True) if td.select_one(".Data02") else ""
    # 「赤松賞 1勝」のように格が名前の後ろに文字で付くこともある
    mg = re.match(r"(.*?)\s+(GIII|GII|GI|L|OP|1勝|2勝|3勝)$", name)
    if mg and not grade:
        name, grade = mg.group(1), mg.group(2)
    race_name = name + GRADE_SUFFIX.get(grade, "")
    d5 = td.select_one(".Data05").get_text(" ", strip=True) if td.select_one(".Data05") else ""
    md = re.match(r"(芝|ダ|障)(\d+)(?:\([^)]*\))?\s+(\d+:\d+\.\d|\d+\.\d)?\s*(良|稍|重|不)?", d5)
    if not md:
        return None
    d3 = td.select_one(".Data03").get_text(" ", strip=True) if td.select_one(".Data03") else ""
    field = re.search(r"(\d+)頭", d3)
    pop = re.search(r"(\d+)人", d3)
    wt = re.search(r"(\d{2}\.\d)\s*$", d3)
    d6 = td.select_one(".Data06").get_text(" ", strip=True) if td.select_one(".Data06") else ""
    passing = re.match(r"([\d-]+)", d6)
    l3 = re.search(r"\((\d+\.\d)\)", d6)
    d7 = td.select_one(".Data07").get_text(" ", strip=True) if td.select_one(".Data07") else ""
    mm = re.search(r"\(([-−]?\d+\.\d)\)", d7)
    return {
        "race_id": m_id.group(1), "date": f"{m.group(1)}-{m.group(2)}-{m.group(3)}", "venue": venue,
        "race_name": race_name, "field": int(field.group(1)) if field else None,
        "pos": int(pos) if pos.isdigit() else None, "weight": to_float(wt.group(1)) if wt else None,
        "surface": md.group(1), "distance": int(md.group(2)), "going": md.group(4) or "良",
        "time": parse_time(md.group(3)) if md.group(3) else None,
        "margin": to_float(mm.group(1).replace("−", "-")) if mm else None,
        "passing": passing.group(1) if passing else "", "pace": "",
        "last3f": to_float(l3.group(1)) if l3 else None,
        "pop": int(pop.group(1)) if pop else None,
    }


def parse(html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    out = {}
    for tr in soup.select("tr.HorseList"):
        a = tr.select_one(".Horse02 a[href]")
        m = re.search(r"/horse/(\w+)", a["href"]) if a else None
        if not m:
            continue
        rows = [r for r in (parse_cell(td) for td in tr.select("td.Past")) if r]
        out[m.group(1)] = sorted(rows, key=lambda r: r["date"])
    return out


def main() -> None:
    race_id = sys.argv[1]
    if len(sys.argv) > 2:
        html = Path(sys.argv[2]).read_text(encoding="utf-8")
    else:
        html = get(requests.Session(), URL.format(race_id=race_id))
    got = parse(html)
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    for hid, rows in got.items():
        new_ids = {r["race_id"] for r in rows}
        old = [r for r in cache.get(hid, []) if r["race_id"] not in new_ids]
        # 馬の成績ページの行は新しい順なので、そろえて新しい順で保存する
        cache[hid] = sorted(old + rows, key=lambda r: r["date"], reverse=True)
        print(f"  {hid}: {len(rows)}走（" + " / ".join(f"{r['date'][5:]} {r['race_name']} {r['pos']}着" for r in rows) + "）")
    SIM_DIR.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    print(f"過去5走ページから {len(got)}頭の成績を保存")


if __name__ == "__main__":
    main()
