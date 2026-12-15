#!/usr/bin/env python3
"""出馬表の「過去5走」ページ（race.netkeiba.com/race/shutuba_past.html）を、データ傾向の分析用に読む。

sim_shutuba_past.py と違い、海外・地方の前走も残し、馬の属性（父・母父・所属・脚質・間隔・性齢・枠など）も取る。
過去のレースのページには、そのレースに出なかった登録馬も載っていることがあるので、着順は結果と突き合わせる。
"""

import re

from bs4 import BeautifulSoup

JRA = ("札幌", "函館", "福島", "新潟", "東京", "中山", "中京", "京都", "阪神", "小倉")
NAR = ("大井", "船橋", "川崎", "浦和", "門別", "盛岡", "水沢", "名古屋", "笠松", "園田", "姫路", "高知", "佐賀", "金沢")


def _txt(el) -> str:
    return el.get_text(" ", strip=True) if el else ""


def _num(s: str | None):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def parse_past(td) -> dict | None:
    d1 = td.select_one(".Data01")
    if not d1:
        return None
    head = _txt(d1)
    m = re.match(r"(\d{4})\.(\d{2})\.(\d{2})\s*(\S+)", head)
    if not m:
        return None
    place = m.group(4)
    venue = next((v for v in JRA if v in place), "")
    kind = "JRA" if venue else ("地方" if any(v in place for v in NAR) else "海外")
    num = td.select_one(".Num")
    pos_s = _txt(num)
    a = td.select_one(".Data02")
    name, grade = _txt(a), ""
    mg = re.match(r"(.*?)\s+(GIII|GII|GI|JpnIII|JpnII|JpnI|G3|G2|G1|L|OP|1勝|2勝|3勝)$", name)
    if mg:
        name, grade = mg.group(1), mg.group(2)
    grade = {"G1": "GI", "G2": "GII", "G3": "GIII", "JpnI": "GI", "JpnII": "GII", "JpnIII": "GIII"}.get(grade, grade)
    d5 = _txt(td.select_one(".Data05"))
    md = re.match(r"(芝|ダ|障)(\d+)", d5)
    d3 = _txt(td.select_one(".Data03"))
    field = re.search(r"(\d+)頭", d3)
    gate = re.search(r"(\d+)番", d3)
    pop = re.search(r"(\d+)人", d3)
    jockey = re.search(r"\d+人\s+(\S+)", d3)
    d6 = _txt(td.select_one(".Data06"))
    passing = re.match(r"([\d-]+)", d6)
    l3 = re.search(r"\((\d+\.\d)\)", d6)
    bw = re.search(r"(\d{3})\(", d6)
    d7 = _txt(td.select_one(".Data07"))
    mm = re.search(r"\(([-−]?\d+\.\d)\)", d7)
    return {
        "date": f"{m.group(1)}-{m.group(2)}-{m.group(3)}", "place": place, "venue": venue, "kind": kind,
        "name": name, "grade": grade, "pos": int(pos_s) if pos_s.isdigit() else None,
        "surface": md.group(1) if md else "", "distance": int(md.group(2)) if md else None,
        "field": int(field.group(1)) if field else None, "gate": int(gate.group(1)) if gate else None,
        "pop": int(pop.group(1)) if pop else None, "jockey": jockey.group(1) if jockey else "",
        "passing": passing.group(1) if passing else "", "last3f": _num(l3.group(1)) if l3 else None,
        "body": int(bw.group(1)) if bw else None,
        "margin": _num(mm.group(1).replace("−", "-")) if mm else None,
    }


def parse(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    out = []
    for tr in soup.select("tr.HorseList"):
        a = tr.select_one(".Horse02 a[href]")
        m = re.search(r"/horse/(\w+)", a["href"]) if a else None
        if not m:
            continue
        tds = tr.find_all("td", recursive=False)
        waku = _txt(tds[0]) if tds else ""
        umaban = _txt(tds[1]) if len(tds) > 1 else ""
        barei = _txt(tr.select_one(".Barei"))
        mb = re.match(r"(牡|牝|セ)(\d+)", barei)
        h6 = _txt(tr.select_one(".Horse06"))
        ms = re.search(r"(逃|先|差|追)", _txt(tr.select_one(".kyakusitu")))
        mi = re.search(r"(連闘|中\d+週|\d+ヶ月半?|休養明け|初出走)", h6)
        jk = tr.select_one(".Jockey a")
        kin = re.search(r"(\d{2}\.\d)", _txt(tr.select_one(".Jockey")))
        wt = re.search(r"(\d{3})kg", _txt(tr.select_one(".Weight")))
        out.append({
            "horse_id": m.group(1), "horse": _txt(a),
            "sire": _txt(tr.select_one(".Horse01")), "dam": _txt(tr.select_one(".Horse03")),
            "damsire": _txt(tr.select_one(".Horse04")).strip("()"),
            "trainer": _txt(tr.select_one(".Horse05")),
            "style": ms.group(1) if ms else "", "interval": mi.group(1) if mi else "",
            "sex": mb.group(1) if mb else "", "age": int(mb.group(2)) if mb else None,
            "jockey": _txt(jk), "kinryo": _num(kin.group(1)) if kin else None,
            "body": int(wt.group(1)) if wt else None,
            "waku": int(waku) if waku.isdigit() else None, "umaban": int(umaban) if umaban.isdigit() else None,
            "past": [r for r in (parse_past(td) for td in tr.select("td.Past")) if r],
        })
    return out
